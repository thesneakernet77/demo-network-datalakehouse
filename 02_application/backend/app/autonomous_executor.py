"""
Autonomous Executor Module - AI-driven action planning and execution.

This module handles:
- Creating action plans from AI analysis results
- Executing action steps autonomously
- Tracking execution progress
- Creating SelfHealingAction records
- Resolving alerts after successful execution

Ported from src/services/autonomousExecutor.ts
"""

import json
import re
import uuid
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from sqlalchemy.orm import Session
from sqlalchemy import select, func

from .models import (
    CellTowerModel,
    KPIMetricsModel,
    AlertModel,
    SelfHealingActionModel,
    AIActionPlanModel,
    AIAlertAnalysisModel,
    LLMConfigModel,
)
from .sensor_generator import generate_all_sensor_data
from .ai_analyzer import AgentAnalysis, get_llm_config
from .llm_queue import llm_queue


class StepType(str, Enum):
    AUTOMATED_HEALING = "automated_healing"
    CREW_DISPATCH = "crew_dispatch"
    CONFIGURATION_CHANGE = "configuration_change"
    MONITORING = "monitoring"


class PlanStatus(str, Enum):
    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ActionStep:
    """Single step in an action plan"""
    step_number: int
    step_type: StepType
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    estimated_duration_seconds: int = 30
    status: StepStatus = StepStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_number": self.step_number,
            "action_type": self.step_type.value,
            "description": self.description,
            "parameters": self.parameters,
            "estimated_duration_seconds": self.estimated_duration_seconds,
            "status": self.status.value,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "result": self.result,
        }


@dataclass
class ActionPlan:
    """Complete action plan for an alert"""
    plan_id: str
    alert_id: str
    tower_id: str
    analysis_id: Optional[str]
    root_cause: str
    priority: str  # low, medium, high, critical
    status: PlanStatus
    steps: List[ActionStep]
    current_step_index: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    execution_log: List[Dict[str, Any]] = field(default_factory=list)
    failure_reason: Optional[str] = None
    success: Optional[bool] = None
    created_actions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "alert_id": self.alert_id,
            "tower_id": self.tower_id,
            "analysis_id": self.analysis_id,
            "root_cause": self.root_cause,
            "priority": self.priority,
            "status": self.status.value,
            "steps": [s.to_dict() for s in self.steps],
            "current_step_index": self.current_step_index,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "execution_log": self.execution_log,
            "failure_reason": self.failure_reason,
            "success": self.success,
            "created_actions": self.created_actions,
        }


# Map action types to SelfHealingAction types
ACTION_TYPE_MAP = {
    "automated_healing": ["LOAD_BALANCE", "PARAMETER_OPTIMIZATION", "CELL_REBOOT", "TRAFFIC_REROUTING"],
    "crew_dispatch": ["TICKET_CREATION"],
    "configuration_change": ["PARAMETER_OPTIMIZATION", "NEIGHBOR_CELL_EXPANSION"],
    "monitoring": ["TICKET_CREATION"],
}


def infer_action_type(description: str) -> str:
    """Infer specific action type from step description"""
    desc_lower = description.lower()

    if "reboot" in desc_lower or "restart" in desc_lower:
        return "CELL_REBOOT"
    elif "load" in desc_lower or "balance" in desc_lower or "redistribute" in desc_lower:
        return "LOAD_BALANCE"
    elif "reroute" in desc_lower or "redirect" in desc_lower or "traffic" in desc_lower:
        return "TRAFFIC_REROUTING"
    elif "parameter" in desc_lower or "optimize" in desc_lower or "adjust" in desc_lower:
        return "PARAMETER_OPTIMIZATION"
    elif "antenna" in desc_lower or "tilt" in desc_lower or "azimuth" in desc_lower:
        return "ANTENNA_ADJUSTMENT"
    elif "neighbor" in desc_lower or "handover" in desc_lower:
        return "NEIGHBOR_CELL_EXPANSION"
    elif "ticket" in desc_lower or "dispatch" in desc_lower or "crew" in desc_lower:
        return "TICKET_CREATION"
    else:
        return "PARAMETER_OPTIMIZATION"


def build_action_plan_prompt(
    analysis: AgentAnalysis,
    tower: CellTowerModel,
    sensor_data: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Build the LLM prompt for action plan generation"""
    system_prompt = """You are an autonomous AI executor for telecommunications networks.
Based on the analysis provided, create an EXECUTABLE action plan with specific steps.

You must create steps that can be executed automatically without human intervention.
Each step should be specific and actionable.

Available action types:
1. automated_healing: Software/config fixes (reboot, optimize, load balance, traffic rerouting)
2. crew_dispatch: Hardware repairs that need field technicians (ONLY for physical issues)
3. configuration_change: Network parameter adjustments
4. monitoring: Set up enhanced tracking

Respond with valid JSON only:
{
    "rootCause": "specific root cause",
    "priority": "critical|high|medium|low",
    "confidence": 0.85,
    "reasoning": "why this plan will resolve the issue",
    "steps": [
        {
            "order": 1,
            "type": "automated_healing|crew_dispatch|configuration_change|monitoring",
            "description": "SPECIFIC action to take",
            "estimated_duration_seconds": 30
        }
    ]
}"""

    # Build context from analysis and sensor data
    context = f"""Based on the AI analysis, create an executable action plan:

**ANALYSIS:**
- Alert ID: {analysis.alert_id}
- Tower: {tower.tower_id} ({tower.city}, {tower.region})
- Root Cause: {analysis.root_cause}
- Urgency: {analysis.urgency_score}/10
- Confidence: {analysis.confidence * 100:.0f}%
- Reasoning: {analysis.reasoning}

**RECOMMENDATIONS FROM ANALYSIS:**
"""
    for i, rec in enumerate(analysis.recommendations, 1):
        rec_text = rec if isinstance(rec, str) else str(rec)
        context += f"{i}. {rec_text}\n"

    context += f"""
**TOWER INFO:**
- Status: {tower.status}
- SLA Tier: {tower.sla_tier}
- Manufacturer: {tower.manufacturer} {tower.hardware_model}
- Backhaul: {tower.backhaul_type} (Redundancy: {'Yes' if tower.has_redundancy else 'No'})

**SENSOR DATA HIGHLIGHTS:**
"""

    # Add antenna issues
    antenna = sensor_data.get("antenna", {})
    if antenna:
        if antenna.get("azimuth_drift", 0) > 2 or antenna.get("tilt_drift", 0) > 1:
            context += f"- ANTENNA DRIFT: {antenna.get('azimuth_drift', 0):.1f}° azimuth, {antenna.get('tilt_drift', 0):.1f}° tilt\n"
        if antenna.get("motor_status", "operational") != "operational":
            context += f"- ANTENNA MOTOR: {antenna.get('motor_status', 'unknown').upper()}\n"

    # Add equipment issues
    equipment = sensor_data.get("equipment", {})
    if equipment:
        components = equipment.get("component_health", [])
        failed = [c for c in components if c.get("status") in ("failed", "critical")]
        if failed:
            context += f"- FAILED COMPONENTS: {', '.join(c.get('component_name', 'Unknown') for c in failed)}\n"
        degraded = [c for c in components if c.get("status") == "degraded"]
        if degraded:
            context += f"- DEGRADED COMPONENTS: {', '.join(c.get('component_name', 'Unknown') for c in degraded)}\n"

    # Add environmental issues
    environmental = sensor_data.get("environmental", {})
    if environmental:
        if environmental.get("power_quality", 100) < 85:
            context += f"- POWER QUALITY: {environmental.get('power_quality', 100):.0f}%\n"
        if environmental.get("cabinet_temperature", 30) > 45:
            context += f"- HIGH TEMP: {environmental.get('cabinet_temperature', 30):.1f}°C\n"
        if environmental.get("interference_level", 0) > 30:
            context += f"- RF INTERFERENCE: {environmental.get('interference_level', 0):.0f}%\n"

    context += """
Create a step-by-step action plan that will be EXECUTED IMMEDIATELY.
Focus on automated actions that don't require physical access.
Only include crew_dispatch for actual hardware failures requiring site visit."""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": context},
    ]


def parse_action_plan_response(
    response_content: str,
    alert_id: str,
    tower_id: str,
    analysis_id: Optional[str],
) -> ActionPlan:
    """Parse LLM response into an ActionPlan object"""
    try:
        # Try to extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', response_content)
        if json_match:
            data = json.loads(json_match.group())
        else:
            raise ValueError("No JSON found in response")
    except (json.JSONDecodeError, ValueError) as e:
        # Return a fallback plan
        return ActionPlan(
            plan_id=f"plan-{uuid.uuid4().hex[:12]}",
            alert_id=alert_id,
            tower_id=tower_id,
            analysis_id=analysis_id,
            root_cause="Unable to parse LLM response",
            priority="medium",
            status=PlanStatus.PENDING,
            steps=[
                ActionStep(
                    step_number=1,
                    step_type=StepType.MONITORING,
                    description="Enhanced monitoring activated - manual review required",
                    estimated_duration_seconds=10,
                )
            ],
            execution_log=[{"error": str(e), "raw_response": response_content[:500]}],
        )

    # Parse steps
    steps = []
    for i, step_data in enumerate(data.get("steps", []), 1):
        step_type_str = step_data.get("type", "monitoring").lower()
        try:
            step_type = StepType(step_type_str)
        except ValueError:
            step_type = StepType.MONITORING

        steps.append(ActionStep(
            step_number=i,
            step_type=step_type,
            description=step_data.get("description", "Execute action"),
            estimated_duration_seconds=step_data.get("estimated_duration_seconds", 30),
        ))

    if not steps:
        # Add default step if none parsed
        steps.append(ActionStep(
            step_number=1,
            step_type=StepType.MONITORING,
            description="Enhanced monitoring activated",
            estimated_duration_seconds=10,
        ))

    # Parse priority
    priority = data.get("priority", "medium").lower()
    if priority not in ("low", "medium", "high", "critical"):
        priority = "medium"

    return ActionPlan(
        plan_id=f"plan-{uuid.uuid4().hex[:12]}",
        alert_id=alert_id,
        tower_id=tower_id,
        analysis_id=analysis_id,
        root_cause=data.get("rootCause", "Unknown root cause"),
        priority=priority,
        status=PlanStatus.PENDING,
        steps=steps,
    )


async def create_action_plan(
    db: Session,
    analysis: AgentAnalysis,
    use_llm: bool = True,
) -> Optional[ActionPlan]:
    """
    Create an action plan based on AI analysis.

    Args:
        db: Database session
        analysis: The AgentAnalysis result
        use_llm: Whether to use LLM to generate plan (vs rule-based)

    Returns:
        ActionPlan or None if creation failed
    """
    # Get tower
    tower_query = select(CellTowerModel).where(CellTowerModel.tower_id == analysis.tower_id)
    tower = db.execute(tower_query).scalar_one_or_none()
    if not tower:
        print(f"❌ Tower {analysis.tower_id} not found for action plan")
        return None

    # Generate sensor data - convert tower model to dict for sensor generator
    tower_dict = {
        "tower_id": tower.tower_id,
        "status": tower.status,
        "latitude": tower.latitude,
        "longitude": tower.longitude,
        "region": tower.region,
        "climate_zone": tower.climate_zone,
        "manufacturer": tower.manufacturer,
        "hardware_model": tower.hardware_model,
    }
    sensor_data = generate_all_sensor_data(tower_dict)

    # Check if analysis recommends autonomous execution
    if not analysis.should_execute_autonomously:
        print(f"⏸️ Analysis recommends manual intervention for {analysis.alert_id[:8]}")
        # Still create a plan for tracking, but mark as pending manual review
        plan = ActionPlan(
            plan_id=f"plan-{uuid.uuid4().hex[:12]}",
            alert_id=analysis.alert_id,
            tower_id=analysis.tower_id,
            analysis_id=None,
            root_cause=f"[MANUAL REVIEW] {analysis.root_cause}",
            priority="high" if analysis.urgency_score >= 7 else "medium",
            status=PlanStatus.PENDING,
            steps=[
                ActionStep(
                    step_number=1,
                    step_type=StepType.CREW_DISPATCH,
                    description=f"Manual review required: {analysis.summary}",
                    estimated_duration_seconds=60,
                ),
                ActionStep(
                    step_number=2,
                    step_type=StepType.MONITORING,
                    description="Enhanced monitoring activated pending resolution",
                    estimated_duration_seconds=10,
                ),
            ],
        )
        return plan

    # Use LLM to generate action plan if available
    if use_llm:
        llm_config = get_llm_config(db)
        if llm_config:
            messages = build_action_plan_prompt(analysis, tower, sensor_data)

            # Build API request
            api_url = llm_config["endpoint_url"]
            headers = {"Content-Type": "application/json"}

            if llm_config.get("api_key"):
                headers["Authorization"] = f"Bearer {llm_config['api_key']}"
            elif llm_config.get("jwt_token"):
                headers["Authorization"] = f"Bearer {llm_config['jwt_token']}"

            payload = {
                "messages": messages,
                "temperature": llm_config.get("temperature", 0.7),
                "max_tokens": llm_config.get("max_tokens", 1500),
            }

            if llm_config.get("model_name"):
                payload["model"] = llm_config["model_name"]

            try:
                job_id = llm_queue.submit_and_process_parallel(
                    messages=messages,
                    provider=llm_config["provider"],
                    api_url=api_url,
                    headers=headers,
                    payload=payload,
                    priority=5,
                )

                result = llm_queue.wait_for_job(job_id, timeout=60.0)

                if result:
                    response_content = ""
                    if "choices" in result and len(result["choices"]) > 0:
                        choice = result["choices"][0]
                        if "message" in choice:
                            response_content = choice["message"].get("content", "")
                        elif "text" in choice:
                            response_content = choice["text"]
                    elif "content" in result:
                        response_content = result["content"]

                    if response_content:
                        plan = parse_action_plan_response(
                            response_content,
                            analysis.alert_id,
                            analysis.tower_id,
                            None,
                        )
                        print(f"🚀 LLM Action Plan Created: {len(plan.steps)} steps for {tower.tower_id}")
                        return plan

            except Exception as e:
                print(f"❌ LLM action plan generation failed: {e}")

    # Fall back to rule-based action plan
    plan = create_rule_based_plan(analysis, tower, sensor_data)
    print(f"📋 Rule-based Action Plan Created: {len(plan.steps)} steps for {tower.tower_id}")
    return plan


def create_rule_based_plan(
    analysis: AgentAnalysis,
    tower: CellTowerModel,
    sensor_data: Dict[str, Any],
) -> ActionPlan:
    """Create a rule-based action plan without LLM"""
    steps = []
    step_num = 0

    root_cause_lower = analysis.root_cause.lower()
    urgency = analysis.urgency_score

    # Determine primary action based on root cause
    if "antenna" in root_cause_lower or "alignment" in root_cause_lower:
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.CONFIGURATION_CHANGE,
            description="Optimize antenna parameters remotely",
            estimated_duration_seconds=30,
        ))
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.CREW_DISPATCH,
            description="Dispatch field crew for antenna realignment verification",
            estimated_duration_seconds=60,
        ))

    elif "power" in root_cause_lower or "battery" in root_cause_lower:
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.MONITORING,
            description="Activate enhanced power monitoring",
            estimated_duration_seconds=10,
        ))
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.CREW_DISPATCH,
            description="Dispatch technician to check power systems",
            estimated_duration_seconds=60,
        ))

    elif "congestion" in root_cause_lower or "capacity" in root_cause_lower or "load" in root_cause_lower:
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.AUTOMATED_HEALING,
            description="Initiate load balancing across neighboring cells",
            estimated_duration_seconds=25,
        ))
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.CONFIGURATION_CHANGE,
            description="Optimize traffic distribution parameters",
            estimated_duration_seconds=20,
        ))

    elif "call drop" in root_cause_lower or "handover" in root_cause_lower:
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.CONFIGURATION_CHANGE,
            description="Adjust handover thresholds and neighbor cell list",
            estimated_duration_seconds=25,
        ))
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.AUTOMATED_HEALING,
            description="Optimize neighbor cell expansion parameters",
            estimated_duration_seconds=20,
        ))

    elif "latency" in root_cause_lower or "backhaul" in root_cause_lower:
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.AUTOMATED_HEALING,
            description="Reroute traffic through alternate backhaul paths",
            estimated_duration_seconds=30,
        ))
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.MONITORING,
            description="Monitor latency improvements",
            estimated_duration_seconds=10,
        ))

    elif "reboot" in root_cause_lower or "cpu" in root_cause_lower or "memory" in root_cause_lower:
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.AUTOMATED_HEALING,
            description="Initiate controlled cell reboot sequence",
            estimated_duration_seconds=45,
        ))
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.MONITORING,
            description="Verify system recovery post-reboot",
            estimated_duration_seconds=15,
        ))

    else:
        # Default actions
        step_num += 1
        steps.append(ActionStep(
            step_number=step_num,
            step_type=StepType.AUTOMATED_HEALING,
            description="Apply parameter optimization based on current conditions",
            estimated_duration_seconds=25,
        ))

    # Always add monitoring as final step
    step_num += 1
    steps.append(ActionStep(
        step_number=step_num,
        step_type=StepType.MONITORING,
        description="Enhanced monitoring activated for 30 minutes",
        estimated_duration_seconds=10,
    ))

    # Determine priority
    if urgency >= 8:
        priority = "critical"
    elif urgency >= 6:
        priority = "high"
    elif urgency >= 4:
        priority = "medium"
    else:
        priority = "low"

    return ActionPlan(
        plan_id=f"plan-{uuid.uuid4().hex[:12]}",
        alert_id=analysis.alert_id,
        tower_id=analysis.tower_id,
        analysis_id=None,
        root_cause=analysis.root_cause,
        priority=priority,
        status=PlanStatus.PENDING,
        steps=steps,
    )


async def execute_step(
    db: Session,
    plan: ActionPlan,
    step: ActionStep,
) -> bool:
    """
    Execute a single step in the action plan.

    Returns True if step completed successfully.
    """
    now = datetime.utcnow()

    # Start step if pending
    if step.status == StepStatus.PENDING:
        step.status = StepStatus.EXECUTING
        step.started_at = now
        plan.execution_log.append({
            "timestamp": now.isoformat(),
            "event": "step_started",
            "step": step.step_number,
            "type": step.step_type.value,
            "description": step.description,
        })

    # Check if enough time has passed (simulated execution)
    if step.started_at:
        elapsed = (now - step.started_at).total_seconds()
        if elapsed < step.estimated_duration_seconds:
            return False  # Still executing

    # Execute based on step type
    try:
        if step.step_type == StepType.AUTOMATED_HEALING:
            result = await execute_automated_healing(db, plan, step)
        elif step.step_type == StepType.CREW_DISPATCH:
            result = execute_crew_dispatch(db, plan, step)
        elif step.step_type == StepType.CONFIGURATION_CHANGE:
            result = execute_configuration_change(db, plan, step)
        elif step.step_type == StepType.MONITORING:
            result = execute_monitoring(db, plan, step)
        else:
            result = "Unknown step type"

        step.status = StepStatus.COMPLETED
        step.completed_at = now
        step.result = result

        plan.execution_log.append({
            "timestamp": now.isoformat(),
            "event": "step_completed",
            "step": step.step_number,
            "result": result,
        })

        return True

    except Exception as e:
        step.status = StepStatus.FAILED
        step.completed_at = now
        step.result = str(e)

        plan.execution_log.append({
            "timestamp": now.isoformat(),
            "event": "step_failed",
            "step": step.step_number,
            "error": str(e),
        })

        return False


async def execute_automated_healing(
    db: Session,
    plan: ActionPlan,
    step: ActionStep,
) -> str:
    """Execute automated healing action"""
    import random

    action_type = infer_action_type(step.description)

    # Create SelfHealingAction record
    max_id_result = db.execute(select(func.max(SelfHealingActionModel.id)))
    next_id = (max_id_result.scalar() or 0) + 1

    action_id = f"ai-heal-{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow()

    action = SelfHealingActionModel(
        id=next_id,
        action_id=action_id,
        alert_id=plan.alert_id,
        tower_id=plan.tower_id,
        action_type=action_type,
        description=f"[AI Autonomous] {step.description}",
        status="COMPLETED",
        start_time=step.started_at or now,
        end_time=now,
        effectiveness_score=80 + random.uniform(0, 15),  # 80-95%
        root_cause_identified=True,
        action_details={"ai_generated": True, "plan_id": plan.plan_id, "step": step.step_number},
    )

    db.add(action)
    plan.created_actions.append(action_id)

    return f"Automated healing completed: {action_type} (ID: {action_id})"


def execute_crew_dispatch(
    db: Session,
    plan: ActionPlan,
    step: ActionStep,
) -> str:
    """Execute crew dispatch action"""
    import random

    # Create a ticket/action for crew dispatch
    max_id_result = db.execute(select(func.max(SelfHealingActionModel.id)))
    next_id = (max_id_result.scalar() or 0) + 1

    action_id = f"ai-dispatch-{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow()

    action = SelfHealingActionModel(
        id=next_id,
        action_id=action_id,
        alert_id=plan.alert_id,
        tower_id=plan.tower_id,
        action_type="TICKET_CREATION",
        description=f"[AI Crew Dispatch] {step.description}",
        status="PENDING",  # Crew dispatch stays pending until manually resolved
        start_time=now,
        effectiveness_score=0,  # Not yet effective
        root_cause_identified=True,
        action_details={
            "ai_generated": True,
            "plan_id": plan.plan_id,
            "step": step.step_number,
            "requires_site_visit": True,
        },
    )

    db.add(action)
    plan.created_actions.append(action_id)

    return f"Crew dispatch ticket created (ID: {action_id})"


def execute_configuration_change(
    db: Session,
    plan: ActionPlan,
    step: ActionStep,
) -> str:
    """Execute configuration change action"""
    # Simulate configuration change
    configs = [
        "Load balancing parameters optimized",
        "Handover thresholds adjusted",
        "Neighbor cell list updated",
        "Power control settings modified",
        "Traffic distribution rebalanced",
    ]

    import random
    config_applied = random.choice(configs)
    return f"Configuration applied: {config_applied}"


def execute_monitoring(
    db: Session,
    plan: ActionPlan,
    step: ActionStep,
) -> str:
    """Execute monitoring setup action"""
    return "Enhanced monitoring activated for affected tower"


async def execute_plan(db: Session, plan: ActionPlan) -> None:
    """
    Execute all steps in an action plan.

    This is called by the background task to process pending plans.
    """
    now = datetime.utcnow()

    # Start execution if pending
    if plan.status == PlanStatus.PENDING:
        plan.status = PlanStatus.EXECUTING
        plan.started_at = now
        plan.execution_log.append({
            "timestamp": now.isoformat(),
            "event": "plan_started",
            "root_cause": plan.root_cause,
        })
        print(f"▶️ Executing AI Plan: {plan.root_cause}")

    # Check if plan contains manual intervention requirement
    if "[MANUAL REVIEW]" in plan.root_cause:
        print(f"⏸️ Plan {plan.plan_id[:12]} requires manual intervention - skipping auto-execution")
        return

    # Execute current step
    if plan.current_step_index < len(plan.steps):
        step = plan.steps[plan.current_step_index]

        completed = await execute_step(db, plan, step)

        if completed:
            plan.current_step_index += 1
            print(f"   Step {step.step_number}/{len(plan.steps)} completed: {step.result}")

    # Check if all steps completed
    all_completed = all(
        s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED)
        for s in plan.steps
    )

    if all_completed:
        plan.status = PlanStatus.COMPLETED
        plan.completed_at = now
        plan.success = True
        plan.execution_log.append({
            "timestamp": now.isoformat(),
            "event": "plan_completed",
            "actions_created": len(plan.created_actions),
        })
        print(f"✅ AI Plan Completed: {plan.root_cause}")

        # Resolve the associated alert
        try:
            alert_query = select(AlertModel).where(AlertModel.alert_id == plan.alert_id)
            alert = db.execute(alert_query).scalar_one_or_none()
            if alert and alert.status == "ACTIVE":
                alert.status = "RESOLVED"
                alert.resolved_at = now
                print(f"   Alert {plan.alert_id[:8]} resolved")
        except Exception as e:
            print(f"   Warning: Could not resolve alert: {e}")

    # Check for failures
    failed_steps = [s for s in plan.steps if s.status == StepStatus.FAILED]
    if failed_steps:
        plan.status = PlanStatus.FAILED
        plan.completed_at = now
        plan.success = False
        plan.failure_reason = f"Step {failed_steps[0].step_number} failed: {failed_steps[0].result}"
        plan.execution_log.append({
            "timestamp": now.isoformat(),
            "event": "plan_failed",
            "reason": plan.failure_reason,
        })
        print(f"❌ AI Plan Failed: {plan.failure_reason}")


def save_plan_to_db(db: Session, plan: ActionPlan) -> None:
    """Save or update action plan in database"""
    try:
        # Check if plan exists
        existing = db.execute(
            select(AIActionPlanModel).where(AIActionPlanModel.plan_id == plan.plan_id)
        ).scalar_one_or_none()

        if existing:
            # Update existing
            existing.status = plan.status.value
            existing.steps = [s.to_dict() for s in plan.steps]
            existing.current_step_index = plan.current_step_index
            existing.started_at = plan.started_at
            existing.completed_at = plan.completed_at
            existing.execution_log = plan.execution_log
            existing.failure_reason = plan.failure_reason
            existing.success = plan.success
            existing.created_actions = plan.created_actions
        else:
            # Create new
            max_id_result = db.execute(select(func.max(AIActionPlanModel.id)))
            next_id = (max_id_result.scalar() or 0) + 1

            db_plan = AIActionPlanModel(
                id=next_id,
                plan_id=plan.plan_id,
                alert_id=plan.alert_id,
                tower_id=plan.tower_id,
                analysis_id=plan.analysis_id,
                root_cause=plan.root_cause,
                priority=plan.priority,
                status=plan.status.value,
                steps=[s.to_dict() for s in plan.steps],
                current_step_index=plan.current_step_index,
                started_at=plan.started_at,
                completed_at=plan.completed_at,
                execution_log=plan.execution_log,
                failure_reason=plan.failure_reason,
                success=plan.success,
                created_actions=plan.created_actions,
            )
            db.add(db_plan)

        db.commit()

    except Exception as e:
        db.rollback()
        print(f"❌ Failed to save plan to database: {e}")
