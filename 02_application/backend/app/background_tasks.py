"""Background tasks for continuous data generation"""
import asyncio
import random
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError, IntegrityError, DBAPIError

from sqlalchemy.dialects.postgresql import insert as pg_insert

from .database import SessionLocal
from .models import CellTowerModel, KPIMetricsModel, AlertModel, SelfHealingActionModel
from .generator import generate_kpi_metrics, generate_alert, generate_self_healing_action
from .slack_service import slack_service
from .weather_service import weather_service, WeatherConditions

# Configuration for historical data generation
# Reduced since data retention service handles tiered aggregation
HISTORICAL_DAYS = 1  # Generate 1 day of historical KPI data on startup (enough to populate charts)
HISTORICAL_INTERVAL_MINUTES = 5  # One record per 5 minutes for historical data

# Max retries for handling write-write conflicts
MAX_RETRIES = 3
RETRY_DELAY = 0.5  # seconds


class BackgroundDataGenerator:
    """Background service that continuously generates KPIs, alerts, and actions"""

    def __init__(self):
        self.running = False
        self.paused = False  # When True, skips data generation cycles
        self.data_ready = False  # True when historical data is loaded and we have tower data
        self.task: Optional[asyncio.Task] = None
        self.insights_task: Optional[asyncio.Task] = None  # AI insights generation task
        self.weather_task: Optional[asyncio.Task] = None   # Weather fetch task
        self.kpi_interval = 5  # Generate KPIs every 5 seconds
        self.insights_interval = 30  # Generate AI insights every 30 seconds
        self.weather_interval = 300  # Fetch weather every 5 minutes (300 seconds)
        self.alert_probability = 0.008  # 0.8% chance per tower per cycle (increased for demo - shows auto-repair)
        # Track running analysis tasks to prevent unbounded accumulation
        self._pending_analysis_tasks: set = set()
        self._max_concurrent_analyses = 5  # Limit concurrent AI analyses

        # === WEATHER DATA ===
        # Cache of tower locations for weather lookup: tower_id -> (lat, lng)
        self._tower_locations: Dict[str, tuple] = {}
        # Cache of weather data per tower: tower_id -> weather_dict
        self._tower_weather: Dict[str, Dict] = {}
        self._last_weather_fetch: Optional[datetime] = None

        # === AI OPTIMIZATION SETTINGS ===
        # LLM sampling: only use LLM for 1 in N alerts, rest use rule-based
        self.llm_sample_rate = 5  # 1 in 5 alerts use LLM (20%), rest use fast rule-based
        self._alert_counter = 0  # Track alerts for sampling

        # Tower cooldown: don't re-analyze same tower within cooldown period
        self.tower_cooldown_minutes = 15  # Minutes before re-analyzing same tower
        self._tower_last_analyzed: dict = {}  # tower_id -> datetime

        # Analysis cache: cache results for similar alert patterns
        self._analysis_cache: dict = {}  # cache_key -> (analysis, timestamp)
        self._cache_ttl_minutes = 30  # Cache entries expire after 30 minutes

        self.stats = {
            "kpis_generated": 0,
            "alerts_generated": 0,
            "actions_generated": 0,
            "insights_generated": 0,
            "last_insights_run": None,
            "last_run": None,
            "cycles": 0,
            "skipped_cycles": 0,  # Track cycles skipped due to pause
            # AI optimization stats
            "ai_analyses_llm": 0,  # Alerts analyzed with LLM
            "ai_analyses_rule_based": 0,  # Alerts analyzed with rules
            "ai_analyses_cached": 0,  # Alerts using cached analysis
            "ai_analyses_cooled_down": 0,  # Alerts skipped due to tower cooldown
            # Weather stats
            "weather_fetches": 0,
            "weather_api_calls": 0,
            "weather_errors": 0,
            "last_weather_fetch": None,
        }

    def pause(self):
        """Pause data generation (keeps loop running but skips generation)"""
        self.paused = True
        print("⏸️ Data generation PAUSED")

    def resume(self):
        """Resume data generation"""
        self.paused = False
        print("▶️ Data generation RESUMED")

    def is_paused(self) -> bool:
        """Check if data generation is paused"""
        return self.paused

    def get_db(self) -> Session:
        """Get database session"""
        return SessionLocal()

    def _sync_tower_statuses_with_alerts(self):
        """Sync tower statuses with existing active alerts at startup.

        This ensures towers show correct status (outage/degraded) based on
        any active alerts that exist in the database.
        """
        db = self.get_db()
        try:
            from sqlalchemy import update as sql_update

            # Get all towers with active CRITICAL alerts -> set to outage
            # Note: severity is stored uppercase in database
            critical_towers_query = select(AlertModel.tower_id).where(
                AlertModel.status == 'ACTIVE',
                AlertModel.severity.in_(['CRITICAL', 'critical'])
            ).distinct()
            critical_result = db.execute(critical_towers_query).fetchall()
            critical_tower_ids = [row[0] for row in critical_result]

            if critical_tower_ids:
                update_stmt = sql_update(CellTowerModel).where(
                    CellTowerModel.tower_id.in_(critical_tower_ids)
                ).values(status='outage')
                db.execute(update_stmt)
                print(f"🔄 Synced {len(critical_tower_ids)} towers to 'outage' status (active CRITICAL alerts)")

            # Get all towers with active WARNING alerts (but not CRITICAL) -> set to degraded
            # Note: severity is stored uppercase in database
            warning_towers_query = select(AlertModel.tower_id).where(
                AlertModel.status == 'ACTIVE',
                AlertModel.severity.in_(['WARNING', 'warning'])
            ).distinct()
            warning_result = db.execute(warning_towers_query).fetchall()
            warning_tower_ids = [row[0] for row in warning_result]

            # Exclude towers that already have critical alerts (they should stay outage)
            warning_only_ids = [tid for tid in warning_tower_ids if tid not in critical_tower_ids]

            if warning_only_ids:
                update_stmt = sql_update(CellTowerModel).where(
                    CellTowerModel.tower_id.in_(warning_only_ids)
                ).values(status='degraded')
                db.execute(update_stmt)
                print(f"🔄 Synced {len(warning_only_ids)} towers to 'degraded' status (active WARNING alerts)")

            db.commit()
            print("✅ Tower status sync complete")

        except Exception as e:
            db.rollback()
            print(f"⚠️ Error syncing tower statuses: {e}")
        finally:
            db.close()

    async def start(self):
        """Start background data generation"""
        if self.running:
            print("⚠️ Background generator already running")
            return

        self.running = True
        self.task = asyncio.create_task(self._run_loop())
        self.insights_task = asyncio.create_task(self._generate_insights_loop())
        self.weather_task = asyncio.create_task(self._weather_fetch_loop())
        print("🚀 Background data generator started")
        print("🧠 AI insights generator started (runs every 30s)")
        print("🌤️ Weather service started (fetches every 5 min)")

        # Sync tower statuses with existing alerts at startup
        self._sync_tower_statuses_with_alerts()

        # Generate historical data in background AFTER startup completes (non-blocking)
        asyncio.create_task(self._ensure_historical_data_background())

    async def _ensure_historical_data_background(self):
        """Background wrapper for historical data generation with error handling"""
        try:
            # Small delay to ensure main loop is running first
            await asyncio.sleep(1)
            print("📊 Starting background historical data check...")

            # CRITICAL: Pause the main generator to prevent ID collisions
            was_paused = self.paused
            self.pause()
            print("⏸️ Paused main generator during historical data creation")

            try:
                await self._ensure_historical_data()
            finally:
                # Resume if it wasn't already paused
                if not was_paused:
                    self.resume()
                    print("▶️ Resumed main generator after historical data creation")

        except Exception as e:
            print(f"❌ Background historical data generation failed: {e}")
            import traceback
            traceback.print_exc()

    async def _ensure_historical_data(self):
        """Ensure we have at least 30 days of historical KPI data"""
        db = self.get_db()
        try:
            # Check if we have towers
            tower_count_result = db.execute(select(func.count(CellTowerModel.tower_id)))
            tower_count = tower_count_result.scalar()

            if tower_count == 0:
                print("📡 No towers found - auto-generating tower data...")
                try:
                    from .generator import generate_all_cell_towers
                    towers_data = generate_all_cell_towers()
                    for idx, tower in enumerate(towers_data, start=1):
                        tower['id'] = idx
                    db.execute(
                        CellTowerModel.__table__.insert(),
                        towers_data
                    )
                    db.commit()
                    tower_count = len(towers_data)
                    print(f"✅ Auto-generated {tower_count} towers")
                except Exception as e:
                    db.rollback()
                    print(f"❌ Failed to auto-generate towers: {e}")
                    import traceback
                    traceback.print_exc()
                    self.data_ready = True
                    return

            # Check how much KPI data we have
            kpi_count_result = db.execute(select(func.count(KPIMetricsModel.id)))
            kpi_count = kpi_count_result.scalar()

            # Only generate historical data if database is completely empty
            # If ANY data exists, skip generation and use existing data
            if kpi_count == 0:
                print(f"📊 No KPI data found - generating {HISTORICAL_DAYS} day(s) of historical data...")
                await self._generate_historical_kpis(db, tower_count)
            else:
                print(f"✅ Existing data found: {kpi_count:,} KPIs - skipping historical generation")

            # Mark data as ready after historical data check/generation
            self.data_ready = True
            print("✅ Backend data is ready for connections")

        except Exception as e:
            print(f"❌ Error checking historical data: {e}")
            import traceback
            traceback.print_exc()
            # Even on error, mark as ready so frontend doesn't hang forever
            self.data_ready = True
        finally:
            db.close()

    async def _generate_historical_kpis(self, db: Session, tower_count: int):
        """Generate historical KPI data for all towers (memory-efficient streaming approach)"""
        import time
        import gc
        start_time = time.time()

        try:
            # Get all tower IDs
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            tower_ids = [row[0] for row in result.all()]

            if not tower_ids:
                print("⚠️ No towers to generate historical data for")
                return

            # Calculate number of records per tower
            records_per_tower = (HISTORICAL_DAYS * 24 * 60) // HISTORICAL_INTERVAL_MINUTES
            total_records_estimate = len(tower_ids) * records_per_tower

            print(f"   Towers: {len(tower_ids)}")
            print(f"   Days: {HISTORICAL_DAYS}, Interval: {HISTORICAL_INTERVAL_MINUTES}m, Records/tower: {records_per_tower}")
            print(f"   Total records to generate: {total_records_estimate:,}")

            # Generate historical KPIs in SMALL batches to control memory
            total_generated = 0
            batch_size = 1000  # Reduced from 10000 to prevent memory explosion
            now = datetime.now()

            # Process towers in chunks to allow memory cleanup between chunks
            tower_chunk_size = 50  # Process 50 towers at a time

            for chunk_start in range(0, len(tower_ids), tower_chunk_size):
                chunk_end = min(chunk_start + tower_chunk_size, len(tower_ids))
                tower_chunk = tower_ids[chunk_start:chunk_end]

                current_batch = []

                # Get fresh max ID at start of each chunk to prevent collisions
                max_id_result = db.execute(select(func.max(KPIMetricsModel.id)))
                id_counter = (max_id_result.scalar() or 0) + 1

                for tower_id in tower_chunk:
                    for i in range(records_per_tower):
                        # Go backwards in time from now
                        minutes_ago = i * HISTORICAL_INTERVAL_MINUTES
                        timestamp = now - timedelta(minutes=minutes_ago)

                        kpi_data = generate_kpi_metrics(tower_id, timestamp)
                        kpi_data['id'] = id_counter
                        id_counter += 1
                        current_batch.append(kpi_data)
                        total_generated += 1

                        # Commit in small batches for memory efficiency
                        if len(current_batch) >= batch_size:
                            insert_stmt = pg_insert(KPIMetricsModel.__table__).values(current_batch)
                            insert_stmt = insert_stmt.on_conflict_do_nothing()
                            db.execute(insert_stmt)
                            db.commit()

                            # Clear batch and force garbage collection
                            current_batch.clear()

                            # Yield to event loop
                            await asyncio.sleep(0)

                # Commit remaining records in this chunk
                if current_batch:
                    insert_stmt = pg_insert(KPIMetricsModel.__table__).values(current_batch)
                    insert_stmt = insert_stmt.on_conflict_do_nothing()
                    db.execute(insert_stmt)
                    db.commit()
                    current_batch.clear()

                # Progress update per chunk
                elapsed = time.time() - start_time
                progress_pct = (total_generated / total_records_estimate) * 100
                records_per_sec = total_generated / elapsed if elapsed > 0 else 0
                print(f"   📊 Processed {chunk_end}/{len(tower_ids)} towers ({progress_pct:.1f}%) | {records_per_sec:.0f} rec/s")

                # Force garbage collection between chunks to free memory
                gc.collect()
                await asyncio.sleep(0.1)  # Small delay to let system breathe

            elapsed = time.time() - start_time
            records_per_sec = total_generated / elapsed if elapsed > 0 else 0
            print(f"✅ Historical KPI generation completed: {total_generated:,} records in {elapsed:.1f}s ({records_per_sec:.0f} rec/s)")

        except Exception as e:
            db.rollback()
            print(f"❌ Error generating historical KPIs: {e}")
            import traceback
            traceback.print_exc()

    async def stop(self):
        """Stop background data generation"""
        self.running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        if self.insights_task:
            self.insights_task.cancel()
            try:
                await self.insights_task
            except asyncio.CancelledError:
                pass
        if self.weather_task:
            self.weather_task.cancel()
            try:
                await self.weather_task
            except asyncio.CancelledError:
                pass
        # Close weather service HTTP client
        await weather_service.close()
        print("🛑 Background data generator stopped")
        print("🛑 AI insights generator stopped")
        print("🛑 Weather service stopped")

    async def _run_loop(self):
        """Main generation loop"""
        while self.running:
            try:
                if self.paused:
                    # Skip generation when paused
                    self.stats["skipped_cycles"] += 1
                else:
                    await self._generate_cycle()
                    self.stats["cycles"] += 1
                    self.stats["last_run"] = datetime.now().isoformat()
            except Exception as e:
                print(f"❌ Background generation error: {e}")

            await asyncio.sleep(self.kpi_interval)

    async def _generate_insights_loop(self):
        """Background loop for generating AI insights every 30 seconds"""
        # Wait for initial data to be ready
        while not self.data_ready and self.running:
            await asyncio.sleep(1)

        print("🧠 AI insights generation loop is now active")

        while self.running:
            try:
                if not self.paused:
                    await self._generate_ai_insights()
                    self.stats["last_insights_run"] = datetime.now().isoformat()
            except Exception as e:
                print(f"❌ AI insights generation error: {e}")
                import traceback
                traceback.print_exc()

            await asyncio.sleep(self.insights_interval)

    async def _weather_fetch_loop(self):
        """Background loop for fetching live weather data"""
        # Wait for initial data to be ready
        while not self.data_ready and self.running:
            await asyncio.sleep(1)

        print("🌤️ Weather fetch loop is now active")

        # Initial fetch
        await self._fetch_weather_for_towers()

        while self.running:
            try:
                await asyncio.sleep(self.weather_interval)
                if not self.paused:
                    await self._fetch_weather_for_towers()
            except Exception as e:
                print(f"❌ Weather fetch error: {e}")
                self.stats["weather_errors"] += 1

    async def _fetch_weather_for_towers(self):
        """Fetch weather data for tower locations with progressive loading."""
        db = self.get_db()
        try:
            # Load tower locations if not cached
            if not self._tower_locations:
                query = select(
                    CellTowerModel.tower_id,
                    CellTowerModel.latitude,
                    CellTowerModel.longitude
                )
                result = db.execute(query)
                for row in result.all():
                    tower_id, lat, lng = row
                    if lat is not None and lng is not None:
                        self._tower_locations[tower_id] = (lat, lng)
                print(f"🌤️ Loaded {len(self._tower_locations)} tower locations for weather")

            if not self._tower_locations:
                return

            # Get unique location grid cells (weather API caches by ~10km grid)
            # Group towers by their rounded coordinates
            location_groups: Dict[str, list] = {}
            for tower_id, (lat, lng) in self._tower_locations.items():
                # Round to 1 decimal (~10km grid) for efficient API usage
                grid_key = f"{round(lat, 1)},{round(lng, 1)}"
                if grid_key not in location_groups:
                    location_groups[grid_key] = []
                location_groups[grid_key].append(tower_id)

            # Progressive loading: limit locations per fetch cycle to respect rate limits
            # Weather service enforces 2s min interval, so 30 requests/min max
            # We'll fetch up to 25 unique locations per cycle
            MAX_LOCATIONS_PER_CYCLE = 25

            # Sort by grid_key to ensure consistent ordering
            all_grid_keys = sorted(location_groups.keys())

            # Track which locations still need fetching (not in weather cache)
            locations_to_fetch = []
            for grid_key in all_grid_keys:
                lat, lng = map(float, grid_key.split(","))
                # Check if we already have cached weather from the service
                cached = weather_service.get_cached_weather(lat, lng)
                if cached is None:
                    locations_to_fetch.append(grid_key)

            # Limit how many we fetch this cycle
            locations_this_cycle = locations_to_fetch[:MAX_LOCATIONS_PER_CYCLE]

            if locations_this_cycle:
                print(f"🌤️ Fetching weather for {len(locations_this_cycle)}/{len(all_grid_keys)} locations (progressive)...")
            else:
                # All locations cached, just update tower weather from cache
                for grid_key, tower_ids in location_groups.items():
                    lat, lng = map(float, grid_key.split(","))
                    cached = weather_service.get_cached_weather(lat, lng)
                    if cached:
                        weather_dict = {
                            "weather_desc": cached.get_weather_description(),
                            "weather_impact": cached.overall_impact,
                            "temperature_outdoor": cached.temperature_c,
                            "precipitation_mm": cached.precipitation_mm,
                            "wind_speed_kmh": cached.wind_speed_kmh,
                            "rain_impact": cached.rain_impact,
                            "temp_impact": cached.temperature_impact,
                            "wind_impact": cached.wind_impact,
                        }
                        for tower_id in tower_ids:
                            self._tower_weather[tower_id] = weather_dict

            # Fetch weather for selected locations (rate limiting handled by service)
            fetched_count = 0
            for grid_key in locations_this_cycle:
                lat, lng = map(float, grid_key.split(","))
                tower_ids = location_groups[grid_key]

                # Get weather from service (rate limiting handled internally)
                weather = await weather_service.fetch_weather(lat, lng)

                if weather:
                    # Convert to dict format for KPI generation
                    weather_dict = {
                        "weather_desc": weather.get_weather_description(),
                        "weather_impact": weather.overall_impact,
                        "temperature_outdoor": weather.temperature_c,
                        "precipitation_mm": weather.precipitation_mm,
                        "wind_speed_kmh": weather.wind_speed_kmh,
                        "rain_impact": weather.rain_impact,
                        "temp_impact": weather.temperature_impact,
                        "wind_impact": weather.wind_impact,
                    }

                    # Assign to all towers in this grid cell
                    for tower_id in tower_ids:
                        self._tower_weather[tower_id] = weather_dict
                    fetched_count += 1

            self._last_weather_fetch = datetime.now()
            self.stats["weather_fetches"] += 1
            self.stats["last_weather_fetch"] = self._last_weather_fetch.isoformat()

            # Get API stats
            api_stats = weather_service.get_stats()
            self.stats["weather_api_calls"] = api_stats.get("api_calls", 0)
            self.stats["weather_rate_limited"] = api_stats.get("rate_limited", 0)

            # Log summary
            coverage = len(self._tower_weather) / len(self._tower_locations) * 100 if self._tower_locations else 0
            impacted_towers = sum(1 for w in self._tower_weather.values() if w.get("weather_impact", 0) > 0.1)
            print(f"🌤️ Weather: {fetched_count} new, {coverage:.0f}% tower coverage, {impacted_towers} impacted towers")

        except Exception as e:
            print(f"❌ Error fetching weather: {e}")
            import traceback
            traceback.print_exc()
            self.stats["weather_errors"] += 1
        finally:
            db.close()

    def get_tower_weather(self, tower_id: str) -> Optional[Dict]:
        """Get cached weather data for a tower"""
        return self._tower_weather.get(tower_id)

    async def _generate_ai_insights(self):
        """Generate AI insights (rule-based, no LLM required)"""
        db = self.get_db()
        try:
            from .ai_insights import generate_rule_based_insights

            # Generate insights
            insights = generate_rule_based_insights(db)

            self.stats["insights_generated"] = len(insights)

            # Log summary every few cycles
            if insights:
                critical_count = len([i for i in insights if i.severity == "critical"])
                warning_count = len([i for i in insights if i.severity == "warning"])
                info_count = len([i for i in insights if i.severity == "info"])
                print(f"🧠 Generated {len(insights)} insights: {critical_count} critical, {warning_count} warning, {info_count} info")

        except Exception as e:
            print(f"❌ Error generating AI insights: {e}")
            import traceback
            traceback.print_exc()
        finally:
            db.close()

    def _get_analysis_cache_key(self, alert_type: str, severity: str, tower_region: str) -> str:
        """Generate cache key for analysis results"""
        return f"{alert_type}:{severity}:{tower_region}"

    def _is_tower_on_cooldown(self, tower_id: str) -> bool:
        """Check if tower was recently analyzed"""
        last_analyzed = self._tower_last_analyzed.get(tower_id)
        if not last_analyzed:
            return False
        cooldown_elapsed = (datetime.now() - last_analyzed).total_seconds() / 60
        return cooldown_elapsed < self.tower_cooldown_minutes

    def _clean_expired_cache(self):
        """Remove expired cache entries"""
        now = datetime.now()
        expired_keys = [
            key for key, (_, timestamp) in self._analysis_cache.items()
            if (now - timestamp).total_seconds() / 60 > self._cache_ttl_minutes
        ]
        for key in expired_keys:
            del self._analysis_cache[key]

    def _should_use_llm(self) -> bool:
        """Determine if this alert should use LLM (sampling)"""
        self._alert_counter += 1
        return self._alert_counter % self.llm_sample_rate == 0

    async def _analyze_and_execute_alert(self, alert_id: str, tower_id: str = None, alert_type: str = None, severity: str = None):
        """
        Analyze a new alert with AI and create/execute action plan.

        This is called automatically when new alerts are generated.
        Includes AI cost optimizations:
        - Tower cooldown (skip if recently analyzed)
        - LLM sampling (only use LLM for 1 in N alerts)
        - Analysis caching (reuse similar analyses)
        """
        db = self.get_db()
        try:
            from .ai_analyzer import analyze_new_alert, analyze_alert_rule_based, get_llm_config
            from .autonomous_executor import create_action_plan, execute_plan, save_plan_to_db
            from .models import AlertModel, CellTowerModel

            # Get alert details if not provided
            if not tower_id or not alert_type or not severity:
                alert = db.execute(
                    select(AlertModel).where(AlertModel.alert_id == alert_id)
                ).scalar_one_or_none()
                if alert:
                    tower_id = alert.tower_id
                    alert_type = alert.type
                    severity = alert.severity

            # OPTIMIZATION 1: Tower cooldown check
            if tower_id and self._is_tower_on_cooldown(tower_id):
                self.stats["ai_analyses_cooled_down"] += 1
                print(f"⏳ Skipping analysis for {alert_id[:8]} - tower {tower_id} on cooldown")
                return

            # Get tower region for cache key
            tower_region = "unknown"
            if tower_id:
                tower = db.execute(
                    select(CellTowerModel).where(CellTowerModel.tower_id == tower_id)
                ).scalar_one_or_none()
                if tower:
                    tower_region = tower.region or "unknown"

            # OPTIMIZATION 2: Check analysis cache
            cache_key = self._get_analysis_cache_key(alert_type or "unknown", severity or "warning", tower_region)
            self._clean_expired_cache()

            cached = self._analysis_cache.get(cache_key)
            if cached:
                cached_analysis, _ = cached
                # Clone cached analysis with new alert ID
                analysis = cached_analysis
                analysis.alert_id = alert_id
                analysis.tower_id = tower_id
                self.stats["ai_analyses_cached"] += 1
                print(f"📦 Using cached analysis for {alert_id[:8]} (key: {cache_key[:20]})")
            else:
                # OPTIMIZATION 3: LLM sampling - only use LLM for 1 in N alerts
                llm_config = get_llm_config(db)
                use_llm = llm_config and self._should_use_llm()

                if use_llm:
                    # Use full LLM analysis
                    analysis = await analyze_new_alert(db, alert_id)
                    self.stats["ai_analyses_llm"] += 1
                    print(f"🧠 LLM analysis for {alert_id[:8]}")
                else:
                    # Use fast rule-based analysis
                    analysis = analyze_alert_rule_based(db, alert_id)
                    self.stats["ai_analyses_rule_based"] += 1
                    print(f"📋 Rule-based analysis for {alert_id[:8]}")

                # Cache the result for future similar alerts
                if analysis and cache_key:
                    self._analysis_cache[cache_key] = (analysis, datetime.now())

            if not analysis:
                return

            # Mark tower as recently analyzed
            if tower_id:
                self._tower_last_analyzed[tower_id] = datetime.now()

            # Create action plan (rule-based, no additional LLM call needed)
            plan = await create_action_plan(db, analysis, use_llm=False)

            if not plan:
                return

            # Save plan to database
            save_plan_to_db(db, plan)

            # Execute if autonomous execution is recommended
            if analysis.should_execute_autonomously:
                print(f"🤖 Auto-executing plan for alert {alert_id[:8]}")
                await execute_plan(db, plan)
                save_plan_to_db(db, plan)

                self.stats["ai_plans_executed"] = self.stats.get("ai_plans_executed", 0) + 1
            else:
                print(f"⏸️ Plan created for {alert_id[:8]} - manual intervention required")
                self.stats["ai_plans_pending_manual"] = self.stats.get("ai_plans_pending_manual", 0) + 1

        except Exception as e:
            print(f"❌ Error analyzing/executing alert {alert_id[:8]}: {e}")
            import traceback
            traceback.print_exc()
        finally:
            db.close()

    async def _generate_cycle(self):
        """Run one cycle of data generation"""
        db = self.get_db()
        try:
            # Get all tower IDs
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            tower_ids = [row[0] for row in result.all()]

            if not tower_ids:
                return  # No towers to generate data for

            # Get next ID for KPIs
            max_kpi_id_result = db.execute(select(func.max(KPIMetricsModel.id)))
            max_kpi_id = max_kpi_id_result.scalar() or 0

            # Get next ID for alerts
            max_alert_id_result = db.execute(select(func.max(AlertModel.id)))
            max_alert_id = max_alert_id_result.scalar() or 0

            # Get next ID for actions
            max_action_id_result = db.execute(select(func.max(SelfHealingActionModel.id)))
            max_action_id = max_action_id_result.scalar() or 0

            timestamp = datetime.now()
            kpi_batch = []
            alert_batch = []
            action_batch = []

            kpi_id = max_kpi_id
            alert_id = max_alert_id
            action_id = max_action_id

            for tower_id in tower_ids:
                # Generate KPI for each tower with weather data
                kpi_id += 1
                weather_data = self._tower_weather.get(tower_id)  # May be None if not fetched yet
                kpi_data = generate_kpi_metrics(tower_id, timestamp, weather_conditions=weather_data)
                kpi_data['id'] = kpi_id
                kpi_batch.append(kpi_data)

                # Randomly generate alerts (with low probability)
                # Weather can increase alert probability
                alert_prob = self.alert_probability
                if weather_data and weather_data.get("weather_impact", 0) > 0.3:
                    # Bad weather increases alert probability by up to 3x
                    alert_prob *= (1 + weather_data["weather_impact"] * 2)

                if random.random() < alert_prob:
                    alert_id += 1
                    alert_data = generate_alert(tower_id)
                    alert_data['id'] = alert_id
                    alert_data['timestamp'] = timestamp  # Use current timestamp
                    alert_data['status'] = 'ACTIVE'  # New alerts are active
                    alert_data['resolved_at'] = None  # New alerts are not resolved
                    alert_batch.append(alert_data)

                    # Generate corresponding action
                    action_id += 1
                    action_data = generate_self_healing_action(tower_id, alert_data['alert_id'])
                    action_data['id'] = action_id
                    action_data['start_time'] = timestamp
                    action_data['status'] = 'PENDING'
                    action_batch.append(action_data)

            # Bulk insert KPIs (use ON CONFLICT DO NOTHING to handle race conditions)
            if kpi_batch:
                insert_stmt = pg_insert(KPIMetricsModel.__table__).values(kpi_batch)
                insert_stmt = insert_stmt.on_conflict_do_nothing()
                db.execute(insert_stmt)
                self.stats["kpis_generated"] += len(kpi_batch)

            # Bulk insert alerts (use ON CONFLICT DO NOTHING to handle race conditions)
            if alert_batch:
                insert_stmt = pg_insert(AlertModel.__table__).values(alert_batch)
                insert_stmt = insert_stmt.on_conflict_do_nothing()
                db.execute(insert_stmt)
                self.stats["alerts_generated"] += len(alert_batch)

                # Sync new alerts to knowledge graph (fire-and-forget)
                try:
                    from .graph_service import graph_service
                    if graph_service.available:
                        for alert_data in alert_batch:
                            graph_service.sync_new_alert(alert_data)
                except Exception:
                    pass  # Graph sync failures are non-blocking

                # Send Slack notifications for critical alerts
                for alert_data in alert_batch:
                    if alert_data.get('severity', '').upper() == 'CRITICAL':
                        asyncio.create_task(
                            slack_service.notify_alert(
                                tower_id=alert_data['tower_id'],
                                alert_type=alert_data.get('type', 'UNKNOWN'),
                                severity=alert_data.get('severity', 'warning'),
                                description=alert_data.get('description', 'Alert detected'),
                                timestamp=alert_data.get('timestamp')
                            )
                        )

                # Update tower status based on alert severity
                # Critical alerts -> outage, Warning alerts -> degraded
                towers_to_outage = set()
                towers_to_degrade = set()
                for alert_data in alert_batch:
                    severity = alert_data.get('severity', '').upper()
                    tower_id = alert_data.get('tower_id')
                    if severity == 'CRITICAL':
                        towers_to_outage.add(tower_id)
                    elif severity == 'WARNING':
                        towers_to_degrade.add(tower_id)

                # Remove towers from degrade set if they're already in outage set
                towers_to_degrade = towers_to_degrade - towers_to_outage

                from sqlalchemy import update as sql_update
                if towers_to_outage:
                    update_stmt = sql_update(CellTowerModel).where(
                        CellTowerModel.tower_id.in_(towers_to_outage)
                    ).values(status='outage')
                    db.execute(update_stmt)

                if towers_to_degrade:
                    # Only degrade towers that aren't already in outage
                    update_stmt = sql_update(CellTowerModel).where(
                        CellTowerModel.tower_id.in_(towers_to_degrade),
                        CellTowerModel.status != 'outage'
                    ).values(status='degraded')
                    db.execute(update_stmt)

                # Trigger autonomous AI analysis for new alerts (always-on mode)
                # Rate limited: only analyze 1 alert per cycle to prevent LLM overload
                # Also limited to max concurrent analyses to prevent memory buildup
                if alert_batch:
                    # Clean up completed tasks
                    self._pending_analysis_tasks = {t for t in self._pending_analysis_tasks if not t.done()}

                    # Only create new task if under limit
                    if len(self._pending_analysis_tasks) < self._max_concurrent_analyses:
                        first_alert = alert_batch[0]
                        task = asyncio.create_task(
                            self._analyze_and_execute_alert(
                                alert_id=first_alert['alert_id'],
                                tower_id=first_alert.get('tower_id'),
                                alert_type=first_alert.get('type'),
                                severity=first_alert.get('severity')
                            )
                        )
                        self._pending_analysis_tasks.add(task)
                    else:
                        # Skip this cycle - too many analyses pending
                        pass

            # Bulk insert actions (use ON CONFLICT DO NOTHING to handle race conditions)
            if action_batch:
                insert_stmt = pg_insert(SelfHealingActionModel.__table__).values(action_batch)
                insert_stmt = insert_stmt.on_conflict_do_nothing()
                db.execute(insert_stmt)
                self.stats["actions_generated"] += len(action_batch)

                # Sync new actions to knowledge graph (fire-and-forget)
                try:
                    from .graph_service import graph_service
                    if graph_service.available:
                        for action_data in action_batch:
                            graph_service.sync_new_action(action_data)
                except Exception:
                    pass  # Graph sync failures are non-blocking

            db.commit()

        except Exception as e:
            db.rollback()
            raise e
        finally:
            db.close()

        # Process existing actions with a fresh session (simulate self-healing)
        await self._process_actions()

    async def _process_actions(self):
        """Process pending/in-progress actions to simulate self-healing with retry on conflict"""
        from sqlalchemy import update, text

        for attempt in range(MAX_RETRIES):
            db = self.get_db()
            try:
                now = datetime.now()
                updated_count = 0
                completed_count = 0

                # === PENDING -> IN_PROGRESS ===
                # Get pending actions that are old enough to potentially start
                pending_query = select(
                    SelfHealingActionModel.id,
                    SelfHealingActionModel.start_time
                ).where(
                    SelfHealingActionModel.status == 'PENDING'
                ).order_by(SelfHealingActionModel.start_time).limit(50)
                result = db.execute(pending_query)
                pending_actions = result.all()

                # Collect action PKs to update to IN_PROGRESS
                actions_to_start = []
                for pk_id, start_time in pending_actions:
                    action_age_seconds = (now - start_time).total_seconds() if start_time else 0
                    # After 10 seconds in PENDING, 35% chance to start per cycle (faster start)
                    if action_age_seconds >= 10 and random.random() < 0.35:
                        actions_to_start.append(pk_id)
                        updated_count += 1

                # Batch update PENDING -> IN_PROGRESS
                if actions_to_start:
                    stmt = update(SelfHealingActionModel).where(
                        SelfHealingActionModel.id.in_(actions_to_start)
                    ).values(status='IN_PROGRESS')
                    db.execute(stmt)
                    db.commit()

                # === IN_PROGRESS -> COMPLETED ===
                # Get in-progress actions that have been running long enough
                in_progress_query = select(
                    SelfHealingActionModel.id,
                    SelfHealingActionModel.start_time
                ).where(
                    SelfHealingActionModel.status == 'IN_PROGRESS'
                ).order_by(SelfHealingActionModel.start_time).limit(50)
                result = db.execute(in_progress_query)
                in_progress_actions = result.all()

                # Collect actions to complete
                actions_to_complete = []
                for pk_id, start_time in in_progress_actions:
                    action_age_seconds = (now - start_time).total_seconds() if start_time else 0
                    # After 20 seconds in IN_PROGRESS, complete with 40% chance per cycle (faster completion)
                    if action_age_seconds >= 20 and random.random() < 0.40:
                        actions_to_complete.append(pk_id)
                        completed_count += 1

                # Batch update IN_PROGRESS -> COMPLETED
                if actions_to_complete:
                    # Get alert_ids for actions we're completing (to resolve alerts)
                    alert_ids_to_resolve = []
                    action_alert_query = select(
                        SelfHealingActionModel.id,
                        SelfHealingActionModel.alert_id
                    ).where(SelfHealingActionModel.id.in_(actions_to_complete))
                    action_alerts = db.execute(action_alert_query).all()
                    action_alert_map = {row[0]: row[1] for row in action_alerts}

                    # Determine success/failure (95% success rate - increased for faster recovery)
                    failed_action_alert_ids = []  # Track alerts from failed actions for dispatch
                    for pk_id in actions_to_complete:
                        is_success = random.random() < 0.91  # ~91% success rate for demo
                        new_status = 'COMPLETED' if is_success else 'FAILED'
                        effectiveness = random.uniform(0.75, 1.0) if is_success else random.uniform(0.0, 0.3)

                        stmt = update(SelfHealingActionModel).where(
                            SelfHealingActionModel.id == pk_id
                        ).values(
                            status=new_status,
                            end_time=now,
                            effectiveness_score=round(effectiveness, 2)
                        )
                        db.execute(stmt)

                        # If action completed successfully, resolve the associated alert
                        if is_success and pk_id in action_alert_map:
                            alert_id = action_alert_map[pk_id]
                            if alert_id:
                                alert_ids_to_resolve.append(alert_id)
                        # If action failed, track for dispatch ticket creation
                        elif not is_success and pk_id in action_alert_map:
                            alert_id = action_alert_map[pk_id]
                            if alert_id:
                                failed_action_alert_ids.append(alert_id)

                    # Import sql_update before either conditional block needs it
                    from sqlalchemy import update as sql_update

                    # Resolve alerts for successfully completed actions
                    if alert_ids_to_resolve:
                        # First, get tower_ids for the alerts being resolved
                        tower_ids_query = select(AlertModel.tower_id).where(
                            AlertModel.alert_id.in_(alert_ids_to_resolve)
                        ).distinct()
                        tower_ids_result = db.execute(tower_ids_query).fetchall()
                        affected_tower_ids = [row[0] for row in tower_ids_result]

                        # Resolve the alerts
                        resolve_stmt = sql_update(AlertModel).where(
                            AlertModel.alert_id.in_(alert_ids_to_resolve),
                            AlertModel.status == 'ACTIVE'
                        ).values(
                            status='RESOLVED',
                            resolved_at=now
                        )
                        db.execute(resolve_stmt)

                        # Update tower status based on remaining active alerts
                        # For each affected tower, check if it has any remaining active alerts
                        for tower_id in affected_tower_ids:
                            # Check for remaining active critical alerts (handle both cases)
                            critical_count = db.execute(
                                select(func.count(AlertModel.id)).where(
                                    AlertModel.tower_id == tower_id,
                                    AlertModel.status == 'ACTIVE',
                                    AlertModel.severity.in_(['CRITICAL', 'critical'])
                                )
                            ).scalar() or 0

                            # Check for remaining active warning alerts (handle both cases)
                            warning_count = db.execute(
                                select(func.count(AlertModel.id)).where(
                                    AlertModel.tower_id == tower_id,
                                    AlertModel.status == 'ACTIVE',
                                    AlertModel.severity.in_(['WARNING', 'warning'])
                                )
                            ).scalar() or 0

                            # Determine new status based on remaining alerts
                            if critical_count > 0:
                                new_status = 'outage'
                            elif warning_count > 0:
                                new_status = 'degraded'
                            else:
                                new_status = 'healthy'

                            # Update tower status
                            update_tower_stmt = sql_update(CellTowerModel).where(
                                CellTowerModel.tower_id == tower_id
                            ).values(status=new_status)
                            db.execute(update_tower_stmt)

                            # Sync tower status to graph (fire-and-forget)
                            try:
                                from .graph_service import graph_service
                                if graph_service.available:
                                    graph_service.sync_tower_status(tower_id, new_status)
                            except Exception:
                                pass

                        # Sync alert resolutions to graph (fire-and-forget)
                        try:
                            from .graph_service import graph_service
                            if graph_service.available:
                                for aid in alert_ids_to_resolve:
                                    graph_service.sync_alert_resolved(aid, now.isoformat())
                        except Exception:
                            pass

                    # Handle failed actions: create dispatch tickets and resolve alerts
                    if failed_action_alert_ids:
                        # Get alert details for dispatch tickets
                        failed_alerts_query = select(
                            AlertModel.alert_id,
                            AlertModel.tower_id,
                            AlertModel.type,
                            AlertModel.severity,
                            AlertModel.description
                        ).where(
                            AlertModel.alert_id.in_(failed_action_alert_ids),
                            AlertModel.status == 'ACTIVE'
                        )
                        failed_alerts = db.execute(failed_alerts_query).all()

                        # Get next available ID for dispatch tickets
                        max_action_id_result = db.execute(select(func.max(SelfHealingActionModel.id)))
                        next_action_id = (max_action_id_result.scalar() or 0) + 1

                        dispatch_tickets = []
                        failed_tower_ids = set()
                        for alert_id, tower_id, alert_type, severity, description in failed_alerts:
                            failed_tower_ids.add(tower_id)
                            # Create dispatch ticket for each failed alert
                            ticket_id = f"DISPATCH-{uuid.uuid4().hex[:8].upper()}"
                            dispatch_tickets.append({
                                'id': next_action_id,
                                'action_id': ticket_id,
                                'tower_id': tower_id,
                                'alert_id': alert_id,
                                'action_type': 'TICKET_CREATION',
                                'description': f"[Auto-Dispatch] Automated healing failed for {alert_type}. {description or 'Manual intervention required.'}",
                                'status': 'PENDING',
                                'start_time': now,
                                'effectiveness_score': 0.0
                            })
                            next_action_id += 1

                        # Bulk insert dispatch tickets (use ON CONFLICT DO NOTHING to handle race conditions)
                        if dispatch_tickets:
                            insert_stmt = pg_insert(SelfHealingActionModel.__table__).values(dispatch_tickets)
                            insert_stmt = insert_stmt.on_conflict_do_nothing()
                            db.execute(insert_stmt)
                            print(f"🎫 Created {len(dispatch_tickets)} dispatch tickets for failed healing actions")

                        # Resolve the failed alerts (they now have dispatch tickets)
                        resolve_failed_stmt = sql_update(AlertModel).where(
                            AlertModel.alert_id.in_(failed_action_alert_ids),
                            AlertModel.status == 'ACTIVE'
                        ).values(
                            status='RESOLVED',
                            resolved_at=now
                        )
                        db.execute(resolve_failed_stmt)

                        # Update tower status for affected towers
                        for tower_id in failed_tower_ids:
                            critical_count = db.execute(
                                select(func.count(AlertModel.id)).where(
                                    AlertModel.tower_id == tower_id,
                                    AlertModel.status == 'ACTIVE',
                                    AlertModel.severity.in_(['CRITICAL', 'critical'])
                                )
                            ).scalar() or 0

                            warning_count = db.execute(
                                select(func.count(AlertModel.id)).where(
                                    AlertModel.tower_id == tower_id,
                                    AlertModel.status == 'ACTIVE',
                                    AlertModel.severity.in_(['WARNING', 'warning'])
                                )
                            ).scalar() or 0

                            if critical_count > 0:
                                new_status = 'outage'
                            elif warning_count > 0:
                                new_status = 'degraded'
                            else:
                                new_status = 'healthy'

                            update_tower_stmt = sql_update(CellTowerModel).where(
                                CellTowerModel.tower_id == tower_id
                            ).values(status=new_status)
                            db.execute(update_tower_stmt)

                    db.commit()

                # Import sql_update for tower status updates (may not be imported if no actions completed above)
                from sqlalchemy import update as sql_update

                # === DISPATCH TICKETS (TICKET_CREATION) -> COMPLETED ===
                # Process dispatch tickets - these represent field technician interventions
                # They take longer but always succeed (technicians fix the issue)
                dispatch_query = select(
                    SelfHealingActionModel.id,
                    SelfHealingActionModel.tower_id,
                    SelfHealingActionModel.start_time
                ).where(
                    SelfHealingActionModel.status.in_(['PENDING', 'IN_PROGRESS']),
                    SelfHealingActionModel.action_type == 'TICKET_CREATION'
                ).order_by(SelfHealingActionModel.start_time).limit(50)
                dispatch_result = db.execute(dispatch_query)
                dispatch_tickets = dispatch_result.all()

                dispatches_to_complete = []
                eligible_dispatch_count = 0
                for pk_id, tower_id, start_time in dispatch_tickets:
                    ticket_age_seconds = (now - start_time).total_seconds() if start_time else 0
                    # Dispatch tickets complete after 60-120 seconds (simulating technician travel + work)
                    # 25% chance per cycle after 45 seconds (increased for faster recovery)
                    if ticket_age_seconds >= 45:
                        eligible_dispatch_count += 1
                        if random.random() < 0.25:
                            dispatches_to_complete.append((pk_id, tower_id))

                # Log dispatch ticket status
                if dispatch_tickets:
                    print(f"📋 Dispatch tickets: {len(dispatch_tickets)} pending/in-progress, {eligible_dispatch_count} eligible (>45s old)")

                # Complete dispatch tickets and heal towers
                if dispatches_to_complete:
                    tower_ids_healed = set()
                    for pk_id, tower_id in dispatches_to_complete:
                        # Mark dispatch as completed with high effectiveness (technician fixed it)
                        stmt = update(SelfHealingActionModel).where(
                            SelfHealingActionModel.id == pk_id
                        ).values(
                            status='COMPLETED',
                            end_time=now,
                            effectiveness_score=0.95  # Technicians are effective
                        )
                        db.execute(stmt)
                        tower_ids_healed.add(tower_id)

                    # Heal towers that had dispatch tickets completed
                    for tower_id in tower_ids_healed:
                        # Check for remaining active alerts (shouldn't be any, but check anyway)
                        critical_count = db.execute(
                            select(func.count(AlertModel.id)).where(
                                AlertModel.tower_id == tower_id,
                                AlertModel.status == 'ACTIVE',
                                AlertModel.severity.in_(['CRITICAL', 'critical'])
                            )
                        ).scalar() or 0

                        warning_count = db.execute(
                            select(func.count(AlertModel.id)).where(
                                AlertModel.tower_id == tower_id,
                                AlertModel.status == 'ACTIVE',
                                AlertModel.severity.in_(['WARNING', 'warning'])
                            )
                        ).scalar() or 0

                        # Only set to healthy if no active alerts
                        if critical_count == 0 and warning_count == 0:
                            update_tower_stmt = sql_update(CellTowerModel).where(
                                CellTowerModel.tower_id == tower_id
                            ).values(status='healthy')
                            db.execute(update_tower_stmt)

                    if dispatches_to_complete:
                        print(f"👷 {len(dispatches_to_complete)} dispatch tickets completed by field technicians")
                    db.commit()

                # === CLEANUP STALE ALERTS ===
                # Resolve alerts that have been active for too long (> 2 minutes)
                # This prevents alert backlog from blocking tower recovery
                stale_cutoff = now - timedelta(minutes=2)
                stale_alerts_stmt = sql_update(AlertModel).where(
                    AlertModel.status.in_(['ACTIVE', 'active', 'Active']),
                    AlertModel.timestamp < stale_cutoff
                ).values(
                    status='RESOLVED',
                    resolved_at=now
                )
                stale_result = db.execute(stale_alerts_stmt)
                stale_count = stale_result.rowcount
                if stale_count > 0:
                    db.commit()
                    print(f"🧹 Cleaned up {stale_count} stale alerts (>2 min old)")

                # === NATURAL RECOVERY for unhealthy towers without active alerts ===
                # Towers that are degraded/outage but have no active alerts should recover

                # Debug: count total active alerts
                total_active_alerts = db.execute(
                    select(func.count(AlertModel.id)).where(
                        AlertModel.status.in_(['ACTIVE', 'active', 'Active'])
                    )
                ).scalar() or 0

                unhealthy_towers_query = select(
                    CellTowerModel.tower_id
                ).where(
                    CellTowerModel.status.in_(['outage', 'degraded', 'maintenance'])
                ).limit(100)
                unhealthy_result = db.execute(unhealthy_towers_query)
                unhealthy_towers = [row[0] for row in unhealthy_result.all()]

                towers_to_heal = []
                towers_no_alerts = 0
                for tower_id in unhealthy_towers:
                    # Check for active alerts (case-insensitive status check)
                    active_alert_count = db.execute(
                        select(func.count(AlertModel.id)).where(
                            AlertModel.tower_id == tower_id,
                            AlertModel.status.in_(['ACTIVE', 'active', 'Active'])
                        )
                    ).scalar() or 0

                    if active_alert_count == 0:
                        towers_no_alerts += 1
                        # No active alerts - tower should recover
                        # 25% chance per cycle for natural recovery (increased for faster healing)
                        if random.random() < 0.25:
                            towers_to_heal.append(tower_id)

                # Log status every time
                if unhealthy_towers:
                    print(f"🏥 Natural recovery: {len(unhealthy_towers)} unhealthy, {towers_no_alerts} without alerts (total active alerts: {total_active_alerts}), {len(towers_to_heal)} recovering")

                if towers_to_heal:
                    heal_stmt = sql_update(CellTowerModel).where(
                        CellTowerModel.tower_id.in_(towers_to_heal)
                    ).values(status='healthy')
                    db.execute(heal_stmt)
                    db.commit()
                    print(f"🔧 {len(towers_to_heal)} towers naturally recovered to healthy")

                # Success - exit retry loop
                return

            except OperationalError as e:
                db.rollback()
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                    continue
                print(f"Error processing actions (attempt {attempt + 1}): {e}")
            except Exception as e:
                db.rollback()
                print(f"Error processing actions: {e}")
                import traceback
                traceback.print_exc()
                return
            finally:
                db.close()

    def get_stats(self) -> dict:
        """Get generation statistics"""
        # Clean up completed tasks before counting
        self._pending_analysis_tasks = {t for t in self._pending_analysis_tasks if not t.done()}
        return {
            **self.stats,
            "running": self.running,
            "paused": self.paused,
            "pending_analysis_tasks": len(self._pending_analysis_tasks),
            "max_concurrent_analyses": self._max_concurrent_analyses,
            # AI optimization settings
            "ai_optimization": {
                "llm_sample_rate": self.llm_sample_rate,
                "tower_cooldown_minutes": self.tower_cooldown_minutes,
                "cache_ttl_minutes": self._cache_ttl_minutes,
                "cache_size": len(self._analysis_cache),
                "towers_on_cooldown": len(self._tower_last_analyzed),
            },
        }

    def get_ai_optimization_settings(self) -> dict:
        """Get current AI optimization settings"""
        return {
            "llm_sample_rate": self.llm_sample_rate,
            "tower_cooldown_minutes": self.tower_cooldown_minutes,
            "cache_ttl_minutes": self._cache_ttl_minutes,
            "cache_size": len(self._analysis_cache),
            "towers_on_cooldown": len(self._tower_last_analyzed),
        }

    def set_ai_optimization_settings(
        self,
        llm_sample_rate: int = None,
        tower_cooldown_minutes: int = None,
        cache_ttl_minutes: int = None,
    ) -> dict:
        """
        Update AI optimization settings.

        Args:
            llm_sample_rate: Use LLM for 1 in N alerts (higher = less AI usage)
            tower_cooldown_minutes: Minutes before re-analyzing same tower
            cache_ttl_minutes: How long to cache analysis results

        Returns:
            Updated settings
        """
        if llm_sample_rate is not None and llm_sample_rate >= 1:
            self.llm_sample_rate = llm_sample_rate
            print(f"🔧 AI optimization: llm_sample_rate = {llm_sample_rate}")

        if tower_cooldown_minutes is not None and tower_cooldown_minutes >= 0:
            self.tower_cooldown_minutes = tower_cooldown_minutes
            print(f"🔧 AI optimization: tower_cooldown_minutes = {tower_cooldown_minutes}")

        if cache_ttl_minutes is not None and cache_ttl_minutes >= 0:
            self._cache_ttl_minutes = cache_ttl_minutes
            print(f"🔧 AI optimization: cache_ttl_minutes = {cache_ttl_minutes}")

        return self.get_ai_optimization_settings()

    def clear_ai_caches(self):
        """Clear all AI optimization caches"""
        self._analysis_cache.clear()
        self._tower_last_analyzed.clear()
        print("🧹 AI caches cleared")
        return {"cleared": True}


# Singleton instance
background_generator = BackgroundDataGenerator()
