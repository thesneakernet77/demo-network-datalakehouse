"""Constants for telco network data generation"""

# Geographic regions
REGIONS = ["NORTH_AMERICA", "SOUTH_AMERICA", "EUROPE", "AFRICA", "ASIA", "OCEANIA"]

# Region coordinates - using tighter land-based bounds to avoid ocean placement
# Rural towers will be placed between cities within these bounds
REGION_COORDINATES = {
    "NORTH_AMERICA": {"lat": [25, 50], "lng": [-125, -70]},
    "SOUTH_AMERICA": {"lat": [-40, 10], "lng": [-75, -40]},
    "EUROPE": {"lat": [36, 65], "lng": [-9, 35]},
    "AFRICA": {"lat": [-34, 35], "lng": [-17, 50]},
    "ASIA": {"lat": [5, 50], "lng": [65, 145]},
    "OCEANIA": {"lat": [-45, -10], "lng": [115, 175]},
}

# Tower distribution per region (total = 2000 for balanced coverage)
TOWERS_PER_REGION = {
    "NORTH_AMERICA": 350,
    "SOUTH_AMERICA": 200,
    "EUROPE": 400,
    "AFRICA": 300,
    "ASIA": 500,
    "OCEANIA": 250,
}

# Equipment manufacturers
MANUFACTURERS = ["Ericsson", "Nokia", "Huawei", "Samsung", "ZTE", "NEC"]

# Hardware models by manufacturer
HARDWARE_MODELS = {
    "Ericsson": ["RBS 6000", "RBS 6100", "AIR 3268", "AIR 6468", "Baseband 6630"],
    "Nokia": ["AirScale", "Flexi Zone", "AirFrame", "MetroHopper", "Flexi Multiradio"],
    "Huawei": ["BBU5900", "DBS5900", "AAU5613", "RRU5258", "ATN 950"],
    "Samsung": ["Compact Macro", "Massive MIMO", "5G RAN", "Virtualized RAN", "Baseband Unit"],
    "ZTE": ["BBU", "RRU", "UniSite", "FlexiSite", "5G AAU"],
    "NEC": ["iParafait", "PASOLINK", "iPasolink", "OpenFlow", "Virtuora"],
}

# Site types and their properties
SITE_TYPES = ["Macro", "Micro", "Small Cell", "Indoor DAS", "Femtocell"]

SITE_TYPE_DISTRIBUTION = {
    "Macro": 0.65,
    "Micro": 0.20,
    "Small Cell": 0.10,
    "Indoor DAS": 0.04,
    "Femtocell": 0.01,
}

# Tower height ranges by site type (meters)
TOWER_HEIGHT_RANGES = {
    "Macro": (30, 60),
    "Micro": (10, 20),
    "Small Cell": (5, 10),
    "Indoor DAS": (3, 8),
    "Femtocell": (2, 4),
}

# Coverage radius by site type (km)
COVERAGE_RADIUS_RANGES = {
    "Macro": (2, 35),
    "Micro": (0.5, 2),
    "Small Cell": (0.1, 0.5),
    "Indoor DAS": (0.05, 0.2),
    "Femtocell": (0.01, 0.05),
}

# Power consumption by site type (kW)
POWER_CONSUMPTION_RANGES = {
    "Macro": (3, 8),
    "Micro": (1, 3),
    "Small Cell": (0.1, 0.5),
    "Indoor DAS": (0.5, 2),
    "Femtocell": (0.01, 0.05),
}

# Technology types
TECHNOLOGIES = ["2G", "3G", "4G", "5G"]

# Frequency bands by technology
FREQUENCY_BANDS = {
    "5G": ["700 MHz", "2600 MHz", "3500 MHz", "26 GHz", "28 GHz", "39 GHz"],
    "4G": ["700 MHz", "800 MHz", "1800 MHz", "2100 MHz", "2600 MHz"],
    "3G": ["900 MHz", "1800 MHz", "2100 MHz"],
    "2G": ["900 MHz", "1800 MHz"],
}

# Site access types
SITE_ACCESS_TYPES = ["Rooftop", "Ground Tower", "Monopole", "Building Mounted", "Pole Mounted"]

# Terrain types
TERRAIN_TYPES = ["Urban", "Suburban", "Rural", "Dense Urban"]

# Backhaul types and capacity ranges (Mbps)
BACKHAUL_TYPES = ["Fiber", "Microwave", "Satellite", "Copper"]
BACKHAUL_CAPACITY_RANGES = {
    "Fiber": (1000, 10000),
    "Microwave": (100, 1000),
    "Satellite": (10, 100),
    "Copper": (10, 100),
}

# Power sources
POWER_SOURCES = ["Grid", "Solar", "Hybrid", "Generator"]

# Climate zones
CLIMATE_ZONES = ["Tropical", "Arid", "Temperate", "Continental", "Polar", "Mediterranean", "Subtropical", "Oceanic"]

# Site owners (legacy - kept for backward compatibility)
SITE_OWNERS = [
    "Verizon", "AT&T", "T-Mobile", "Vodafone", "Orange", "China Mobile",
    "Telefonica", "Deutsche Telekom", "BT Group", "NTT Docomo",
    "American Tower", "Crown Castle", "SBA Communications",
]

# ============================================
# Geographic Filtering Configuration
# ============================================

# Geographic regions for dashboard filtering
GEOGRAPHIC_REGIONS = [
    "USA", "CANADA", "SOUTH_AMERICA", "IRELAND", "UK",
    "EUROPE", "AFRICA", "MIDDLE_EAST", "APAC", "AUSTRALIA_NZ"
]

# Providers by geographic region (4 fictional providers per region)
PROVIDERS_BY_REGION = {
    "USA": ["StarLink Mobile", "Liberty Wireless", "Eagle Telecom", "Frontier Connect"],
    "CANADA": ["Maple Communications", "Northern Bell", "Aurora Wireless", "Pacific Link"],
    "SOUTH_AMERICA": ["Sol Telecom", "Andes Mobile", "Rio Connect", "Pampas Wireless"],
    "IRELAND": ["Celtic Mobile", "Emerald Telecom", "Shannon Wireless", "Clover Connect"],
    "UK": ["Britannia Mobile", "Crown Telecom", "Thames Wireless", "Sterling Connect"],
    "EUROPE": ["Europa Telecom", "Continental Mobile", "Alpine Wireless", "Rhine Connect"],
    "AFRICA": ["Savanna Mobile", "Sahara Telecom", "Serengeti Wireless", "Nile Connect"],
    "MIDDLE_EAST": ["Oasis Telecom", "Desert Mobile", "Crescent Wireless", "Gulf Connect"],
    "APAC": ["Pacific Rim Mobile", "Dragon Telecom", "Lotus Wireless", "Orient Connect"],
    "AUSTRALIA_NZ": ["Outback Mobile", "Southern Cross Telecom", "Kiwi Wireless", "Coral Connect"],
}

# AAU manufacturers and models
AAU_MANUFACTURERS = {
    "Ericsson": ["AIR 6449", "AIR 6419", "AIR 3268", "AIR 6488"],
    "Nokia": ["AEQD", "AEHC", "AEHF", "AEMD"],
    "Huawei": ["AAU5613", "AAU5614", "AAU5639", "AAU5912"],
    "Samsung": ["MT6407", "MT6408", "MT6409", "MT6410"],
    "ZTE": ["A9611", "A9614", "A9621", "A9631"],
}

# HVAC manufacturers
HVAC_MANUFACTURERS = ["Vertiv", "Schneider Electric", "Emerson", "Delta", "Huawei NetEngine"]

# SMSC/HLR network element names by region
CORE_ELEMENT_NAMES = {
    "USA": {
        "smsc": ["SMSC-US-EAST", "SMSC-US-WEST", "SMSC-US-CENTRAL", "SMSC-US-SOUTH"],
        "hlr": ["HLR-US-PRIMARY", "HLR-US-SECONDARY", "HLR-US-DR"],
    },
    "CANADA": {
        "smsc": ["SMSC-CA-EAST", "SMSC-CA-WEST"],
        "hlr": ["HLR-CA-PRIMARY", "HLR-CA-SECONDARY"],
    },
    "SOUTH_AMERICA": {
        "smsc": ["SMSC-SA-BRAZIL", "SMSC-SA-ANDEAN", "SMSC-SA-SOUTH"],
        "hlr": ["HLR-SA-PRIMARY", "HLR-SA-SECONDARY"],
    },
    "IRELAND": {
        "smsc": ["SMSC-IE-DUBLIN"],
        "hlr": ["HLR-IE-PRIMARY"],
    },
    "UK": {
        "smsc": ["SMSC-UK-LONDON", "SMSC-UK-MANCHESTER"],
        "hlr": ["HLR-UK-PRIMARY", "HLR-UK-SECONDARY"],
    },
    "EUROPE": {
        "smsc": ["SMSC-EU-WEST", "SMSC-EU-CENTRAL", "SMSC-EU-NORTH", "SMSC-EU-SOUTH"],
        "hlr": ["HLR-EU-PRIMARY", "HLR-EU-SECONDARY", "HLR-EU-DR"],
    },
    "AFRICA": {
        "smsc": ["SMSC-AF-NORTH", "SMSC-AF-SOUTH", "SMSC-AF-WEST", "SMSC-AF-EAST"],
        "hlr": ["HLR-AF-PRIMARY", "HLR-AF-SECONDARY"],
    },
    "MIDDLE_EAST": {
        "smsc": ["SMSC-ME-GULF", "SMSC-ME-LEVANT"],
        "hlr": ["HLR-ME-PRIMARY", "HLR-ME-SECONDARY"],
    },
    "APAC": {
        "smsc": ["SMSC-AP-EAST", "SMSC-AP-SOUTH", "SMSC-AP-SOUTHEAST", "SMSC-AP-JAPAN"],
        "hlr": ["HLR-AP-PRIMARY", "HLR-AP-SECONDARY", "HLR-AP-DR"],
    },
    "AUSTRALIA_NZ": {
        "smsc": ["SMSC-ANZ-SYDNEY", "SMSC-ANZ-MELBOURNE"],
        "hlr": ["HLR-ANZ-PRIMARY", "HLR-ANZ-SECONDARY"],
    },
}

# Alert types
ALERT_TYPES = [
    "CELL_OUTAGE",
    "DEGRADED_SERVICE",
    "HIGH_CALL_DROP",
    "CONGESTION",
    "EQUIPMENT_FAILURE",
    "HANDOVER_ISSUES",
    "HIGH_LATENCY",
    "PACKET_LOSS",
    "HIGH_CPU_USAGE",
    "HIGH_MEMORY_USAGE",
    "HIGH_TEMPERATURE",
]

# Alert severities
ALERT_SEVERITIES = ["CRITICAL", "WARNING", "INFO"]

# Action types
ACTION_TYPES = [
    "LOAD_BALANCE",
    "PARAMETER_OPTIMIZATION",
    "CELL_REBOOT",
    "TRAFFIC_REROUTING",
    "ANTENNA_ADJUSTMENT",
    "TICKET_CREATION",
    "NEIGHBOR_CELL_EXPANSION",
]

# KPI thresholds for anomaly detection
KPI_THRESHOLDS = {
    "call_setup_success_rate": {"critical": 85, "warning": 90, "healthy": 95},
    "call_drop_rate": {"critical": 8, "warning": 4, "healthy": 2},
    "handover_success_rate": {"critical": 80, "warning": 88, "healthy": 92},
    "rrc_success_rate": {"critical": 85, "warning": 90, "healthy": 95},
    "avg_latency": {"critical": 150, "warning": 80, "healthy": 30},
    "packet_loss_rate": {"critical": 5, "warning": 2, "healthy": 1},
    "cpu_utilization": {"critical": 95, "warning": 85, "healthy": 70},
    "memory_utilization": {"critical": 90, "warning": 80, "healthy": 65},
    "temperature": {"critical": 80, "warning": 70, "healthy": 55},
}

# Failure probabilities (per hour per tower)
FAILURE_PROBABILITIES = {
    "CELL_OUTAGE": 0.001,
    "DEGRADED_SERVICE": 0.01,
    "HIGH_CALL_DROP": 0.02,
    "CONGESTION": 0.05,
    "EQUIPMENT_FAILURE": 0.005,
    "HANDOVER_ISSUES": 0.03,
}

# Action effectiveness ranges
ACTION_EFFECTIVENESS = {
    "LOAD_BALANCE": (70, 95),
    "PARAMETER_OPTIMIZATION": (60, 90),
    "CELL_REBOOT": (80, 100),
    "TRAFFIC_REROUTING": (75, 95),
    "ANTENNA_ADJUSTMENT": (65, 85),
    "TICKET_CREATION": (50, 70),
    "NEIGHBOR_CELL_EXPANSION": (70, 90),
}

# City to geographic region mapping (for dashboard filtering)
CITY_TO_GEOGRAPHIC_REGION = {
    # USA
    "New York": "USA", "Los Angeles": "USA", "Chicago": "USA", "Houston": "USA",
    "Phoenix": "USA", "Dallas": "USA", "San Francisco": "USA", "Seattle": "USA",
    "Denver": "USA", "Miami": "USA", "Atlanta": "USA", "Boston": "USA",
    "Detroit": "USA", "Minneapolis": "USA", "San Diego": "USA", "Tampa": "USA",
    "Orlando": "USA", "Las Vegas": "USA", "Portland": "USA", "Charlotte": "USA",
    "Nashville": "USA", "Austin": "USA", "San Antonio": "USA", "Philadelphia": "USA",
    "Washington DC": "USA", "Omaha": "USA", "Kansas City": "USA", "Oklahoma City": "USA",
    "Tulsa": "USA", "Wichita": "USA", "Albuquerque": "USA", "Salt Lake City": "USA",
    "Boise": "USA", "Billings": "USA", "Fargo": "USA", "Des Moines": "USA",
    "Little Rock": "USA", "Memphis": "USA", "Louisville": "USA", "Indianapolis": "USA",
    "Sioux Falls": "USA", "Rapid City": "USA", "Cheyenne": "USA", "Casper": "USA",
    "El Paso": "USA", "Lubbock": "USA", "Amarillo": "USA", "Midland": "USA",
    "Spokane": "USA", "Reno": "USA", "Tucson": "USA", "Colorado Springs": "USA",
    "Anchorage": "USA", "Fairbanks": "USA",
    # Canada
    "Toronto": "CANADA", "Vancouver": "CANADA", "Montreal": "CANADA", "Calgary": "CANADA",
    "Edmonton": "CANADA", "Ottawa": "CANADA", "Winnipeg": "CANADA", "Saskatoon": "CANADA",
    "Regina": "CANADA", "Halifax": "CANADA", "St. John's": "CANADA",
    # Mexico (grouped with South America for simplicity)
    "Mexico City": "SOUTH_AMERICA", "Guadalajara": "SOUTH_AMERICA", "Monterrey": "SOUTH_AMERICA",
    "Tijuana": "SOUTH_AMERICA", "Cancun": "SOUTH_AMERICA",
    # South America
    "São Paulo": "SOUTH_AMERICA", "Rio de Janeiro": "SOUTH_AMERICA", "Brasília": "SOUTH_AMERICA",
    "Salvador": "SOUTH_AMERICA", "Fortaleza": "SOUTH_AMERICA", "Belo Horizonte": "SOUTH_AMERICA",
    "Manaus": "SOUTH_AMERICA", "Curitiba": "SOUTH_AMERICA", "Recife": "SOUTH_AMERICA",
    "Porto Alegre": "SOUTH_AMERICA", "Buenos Aires": "SOUTH_AMERICA", "Córdoba": "SOUTH_AMERICA",
    "Rosario": "SOUTH_AMERICA", "Mendoza": "SOUTH_AMERICA", "Lima": "SOUTH_AMERICA",
    "Bogotá": "SOUTH_AMERICA", "Santiago": "SOUTH_AMERICA", "Caracas": "SOUTH_AMERICA",
    "Quito": "SOUTH_AMERICA", "Medellín": "SOUTH_AMERICA", "Cali": "SOUTH_AMERICA",
    "Montevideo": "SOUTH_AMERICA", "Asunción": "SOUTH_AMERICA", "La Paz": "SOUTH_AMERICA",
    "Guayaquil": "SOUTH_AMERICA",
    # Ireland
    "Dublin": "IRELAND", "Cork": "IRELAND", "Galway": "IRELAND", "Limerick": "IRELAND",
    # UK
    "London": "UK", "Manchester": "UK", "Birmingham": "UK", "Edinburgh": "UK",
    "Glasgow": "UK", "Leeds": "UK", "Liverpool": "UK", "Bristol": "UK",
    # Europe
    "Paris": "EUROPE", "Lyon": "EUROPE", "Marseille": "EUROPE", "Amsterdam": "EUROPE",
    "Brussels": "EUROPE", "Berlin": "EUROPE", "Munich": "EUROPE", "Frankfurt": "EUROPE",
    "Hamburg": "EUROPE", "Cologne": "EUROPE", "Zurich": "EUROPE", "Geneva": "EUROPE",
    "Madrid": "EUROPE", "Barcelona": "EUROPE", "Valencia": "EUROPE", "Seville": "EUROPE",
    "Rome": "EUROPE", "Milan": "EUROPE", "Naples": "EUROPE", "Lisbon": "EUROPE",
    "Porto": "EUROPE", "Athens": "EUROPE", "Stockholm": "EUROPE", "Oslo": "EUROPE",
    "Copenhagen": "EUROPE", "Helsinki": "EUROPE", "Vienna": "EUROPE", "Prague": "EUROPE",
    "Warsaw": "EUROPE", "Budapest": "EUROPE", "Bucharest": "EUROPE", "Sofia": "EUROPE",
    # Africa
    "Cairo": "AFRICA", "Alexandria": "AFRICA", "Giza": "AFRICA", "Luxor": "AFRICA",
    "Aswan": "AFRICA", "Casablanca": "AFRICA", "Rabat": "AFRICA", "Marrakech": "AFRICA",
    "Fes": "AFRICA", "Tangier": "AFRICA", "Lagos": "AFRICA", "Abuja": "AFRICA",
    "Kano": "AFRICA", "Ibadan": "AFRICA", "Port Harcourt": "AFRICA", "Johannesburg": "AFRICA",
    "Cape Town": "AFRICA", "Durban": "AFRICA", "Pretoria": "AFRICA", "Nairobi": "AFRICA",
    "Mombasa": "AFRICA", "Addis Ababa": "AFRICA", "Dar es Salaam": "AFRICA",
    "Kinshasa": "AFRICA", "Luanda": "AFRICA", "Accra": "AFRICA",
    # Middle East
    "Dubai": "MIDDLE_EAST", "Abu Dhabi": "MIDDLE_EAST", "Sharjah": "MIDDLE_EAST",
    "Riyadh": "MIDDLE_EAST", "Jeddah": "MIDDLE_EAST", "Mecca": "MIDDLE_EAST",
    "Medina": "MIDDLE_EAST", "Dammam": "MIDDLE_EAST", "Tehran": "MIDDLE_EAST",
    "Mashhad": "MIDDLE_EAST", "Isfahan": "MIDDLE_EAST", "Tabriz": "MIDDLE_EAST",
    "Istanbul": "MIDDLE_EAST", "Ankara": "MIDDLE_EAST", "Izmir": "MIDDLE_EAST",
    "Baghdad": "MIDDLE_EAST", "Basra": "MIDDLE_EAST", "Erbil": "MIDDLE_EAST",
    "Tel Aviv": "MIDDLE_EAST", "Jerusalem": "MIDDLE_EAST", "Haifa": "MIDDLE_EAST",
    "Amman": "MIDDLE_EAST", "Beirut": "MIDDLE_EAST", "Damascus": "MIDDLE_EAST",
    "Kuwait City": "MIDDLE_EAST", "Doha": "MIDDLE_EAST", "Manama": "MIDDLE_EAST",
    "Muscat": "MIDDLE_EAST",
    # APAC
    "Tokyo": "APAC", "Osaka": "APAC", "Yokohama": "APAC", "Nagoya": "APAC",
    "Sapporo": "APAC", "Fukuoka": "APAC", "Kobe": "APAC", "Kyoto": "APAC",
    "Beijing": "APAC", "Shanghai": "APAC", "Guangzhou": "APAC", "Shenzhen": "APAC",
    "Chengdu": "APAC", "Chongqing": "APAC", "Tianjin": "APAC", "Wuhan": "APAC",
    "Xi'an": "APAC", "Hangzhou": "APAC", "Hong Kong": "APAC", "Seoul": "APAC",
    "Busan": "APAC", "Incheon": "APAC", "Taipei": "APAC", "Kaohsiung": "APAC",
    "Singapore": "APAC", "Bangkok": "APAC", "Chiang Mai": "APAC", "Jakarta": "APAC",
    "Surabaya": "APAC", "Bandung": "APAC", "Manila": "APAC", "Cebu": "APAC",
    "Ho Chi Minh City": "APAC", "Hanoi": "APAC", "Kuala Lumpur": "APAC",
    "Mumbai": "APAC", "Delhi": "APAC", "Bangalore": "APAC", "Chennai": "APAC",
    "Kolkata": "APAC", "Hyderabad": "APAC", "Ahmedabad": "APAC", "Pune": "APAC",
    "Karachi": "APAC", "Lahore": "APAC", "Islamabad": "APAC", "Dhaka": "APAC",
    "Colombo": "APAC", "Kathmandu": "APAC",
    # Australia & New Zealand
    "Sydney": "AUSTRALIA_NZ", "Melbourne": "AUSTRALIA_NZ", "Brisbane": "AUSTRALIA_NZ",
    "Gold Coast": "AUSTRALIA_NZ", "Cairns": "AUSTRALIA_NZ", "Perth": "AUSTRALIA_NZ",
    "Adelaide": "AUSTRALIA_NZ", "Canberra": "AUSTRALIA_NZ", "Darwin": "AUSTRALIA_NZ",
    "Hobart": "AUSTRALIA_NZ", "Auckland": "AUSTRALIA_NZ", "Wellington": "AUSTRALIA_NZ",
    "Christchurch": "AUSTRALIA_NZ", "Hamilton": "AUSTRALIA_NZ",
}

# Default geographic region by base region (fallback mapping)
REGION_TO_GEOGRAPHIC_REGION = {
    "NORTH_AMERICA": "USA",  # Default to USA, will be overridden by city lookup
    "SOUTH_AMERICA": "SOUTH_AMERICA",
    "EUROPE": "EUROPE",
    "AFRICA": "AFRICA",
    "ASIA": "APAC",
    "OCEANIA": "AUSTRALIA_NZ",
}

# Cities by region (expanded for better geographic coverage)
CITIES_BY_REGION = {
    "NORTH_AMERICA": [
        # USA - Major Cities
        "New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Dallas", "San Francisco",
        "Seattle", "Denver", "Miami", "Atlanta", "Boston", "Detroit", "Minneapolis",
        "San Diego", "Tampa", "Orlando", "Las Vegas", "Portland", "Charlotte",
        "Nashville", "Austin", "San Antonio", "Philadelphia", "Washington DC",
        # USA - Rural/Plains States (for better geographic coverage)
        "Omaha", "Kansas City", "Oklahoma City", "Tulsa", "Wichita",  # Great Plains
        "Albuquerque", "Salt Lake City", "Boise", "Billings", "Fargo",  # Mountain/Northern Plains
        "Des Moines", "Little Rock", "Memphis", "Louisville", "Indianapolis",  # Midwest
        "Sioux Falls", "Rapid City", "Cheyenne", "Casper",  # Dakotas/Wyoming
        "El Paso", "Lubbock", "Amarillo", "Midland",  # West Texas
        "Spokane", "Reno", "Tucson", "Colorado Springs",  # Mountain West
        "Anchorage", "Fairbanks",  # Alaska
        # Canada
        "Toronto", "Vancouver", "Montreal", "Calgary", "Edmonton", "Ottawa", "Winnipeg",
        "Saskatoon", "Regina", "Halifax", "St. John's",  # Additional Canadian cities
        # Mexico
        "Mexico City", "Guadalajara", "Monterrey", "Tijuana", "Cancun",
    ],
    "SOUTH_AMERICA": [
        # Brazil
        "São Paulo", "Rio de Janeiro", "Brasília", "Salvador", "Fortaleza", "Belo Horizonte",
        "Manaus", "Curitiba", "Recife", "Porto Alegre",
        # Argentina
        "Buenos Aires", "Córdoba", "Rosario", "Mendoza",
        # Other countries
        "Lima", "Bogotá", "Santiago", "Caracas", "Quito", "Medellín", "Cali",
        "Montevideo", "Asunción", "La Paz", "Guayaquil",
    ],
    "EUROPE": [
        # UK & Ireland
        "London", "Manchester", "Birmingham", "Edinburgh", "Glasgow",
        "Dublin", "Cork", "Galway", "Limerick",  # Ireland - ensure Irish providers get towers
        # Western Europe
        "Paris", "Lyon", "Marseille", "Amsterdam", "Brussels", "Berlin", "Munich",
        "Frankfurt", "Hamburg", "Cologne", "Zurich", "Geneva",
        # Southern Europe
        "Madrid", "Barcelona", "Valencia", "Seville", "Rome", "Milan", "Naples",
        "Lisbon", "Porto", "Athens",
        # Northern Europe
        "Stockholm", "Oslo", "Copenhagen", "Helsinki",
        # Central/Eastern Europe
        "Vienna", "Prague", "Warsaw", "Budapest", "Bucharest", "Sofia",
    ],
    "AFRICA": [
        # North Africa
        "Cairo", "Alexandria", "Giza", "Luxor", "Aswan",
        "Casablanca", "Rabat", "Marrakech", "Fes", "Tangier",
        "Tunis", "Sfax", "Sousse",
        "Algiers", "Oran", "Constantine",
        "Tripoli", "Benghazi", "Misrata",
        # West Africa
        "Lagos", "Abuja", "Kano", "Ibadan", "Port Harcourt",
        "Accra", "Kumasi", "Tamale",
        "Abidjan", "Bouaké", "Yamoussoukro",
        "Dakar", "Thiès", "Saint-Louis",
        "Bamako", "Sikasso",
        "Ouagadougou", "Bobo-Dioulasso",
        "Niamey", "Zinder",
        "Conakry", "Nzérékoré",
        "Freetown", "Bo",
        "Monrovia",
        # East Africa
        "Nairobi", "Mombasa", "Kisumu", "Nakuru",
        "Addis Ababa", "Dire Dawa", "Mekelle", "Gondar",
        "Dar es Salaam", "Dodoma", "Mwanza", "Arusha", "Zanzibar",
        "Kampala", "Entebbe", "Gulu",
        "Kigali", "Butare",
        "Bujumbura",
        "Mogadishu", "Hargeisa",
        "Djibouti City",
        "Asmara",
        # Central Africa
        "Kinshasa", "Lubumbashi", "Mbuji-Mayi", "Kisangani", "Goma",
        "Brazzaville", "Pointe-Noire",
        "Douala", "Yaoundé", "Garoua", "Bamenda",
        "Libreville", "Port-Gentil",
        "Bangui",
        "N'Djamena", "Moundou",
        "Malabo", "Bata",
        # Southern Africa
        "Johannesburg", "Cape Town", "Durban", "Pretoria", "Port Elizabeth",
        "Bloemfontein", "East London", "Polokwane", "Nelspruit", "Kimberley",
        "Harare", "Bulawayo", "Mutare",
        "Lusaka", "Kitwe", "Ndola", "Livingstone",
        "Lilongwe", "Blantyre",
        "Maputo", "Beira", "Nampula",
        "Luanda", "Huambo", "Lobito", "Benguela",
        "Windhoek", "Walvis Bay",
        "Gaborone", "Francistown",
        "Maseru",
        "Mbabane",
        "Antananarivo", "Toamasina", "Antsirabe",
        "Port Louis",
    ],
    "ASIA": [
        # East Asia - Japan
        "Tokyo", "Osaka", "Yokohama", "Nagoya", "Sapporo", "Fukuoka", "Kobe",
        "Kyoto", "Kawasaki", "Hiroshima", "Sendai", "Naha",
        # East Asia - China
        "Beijing", "Shanghai", "Guangzhou", "Shenzhen", "Chengdu", "Chongqing",
        "Tianjin", "Wuhan", "Xi'an", "Hangzhou", "Nanjing", "Shenyang",
        "Harbin", "Dalian", "Qingdao", "Zhengzhou", "Kunming", "Changsha",
        "Xiamen", "Fuzhou", "Nanning", "Guiyang", "Lanzhou", "Urumqi",
        "Hong Kong", "Macau",
        # East Asia - Korea & Taiwan
        "Seoul", "Busan", "Incheon", "Daegu", "Daejeon", "Gwangju",
        "Taipei", "Kaohsiung", "Taichung", "Tainan",
        # Southeast Asia
        "Singapore",
        "Bangkok", "Chiang Mai", "Phuket", "Pattaya", "Hat Yai",
        "Jakarta", "Surabaya", "Bandung", "Medan", "Semarang", "Makassar",
        "Denpasar", "Palembang", "Yogyakarta",
        "Manila", "Cebu", "Davao", "Quezon City",
        "Ho Chi Minh City", "Hanoi", "Da Nang", "Hai Phong", "Can Tho",
        "Kuala Lumpur", "George Town", "Johor Bahru", "Ipoh", "Kuching",
        "Yangon", "Mandalay", "Naypyidaw",
        "Phnom Penh", "Siem Reap",
        "Vientiane", "Luang Prabang",
        # South Asia - India
        "Mumbai", "Delhi", "Bangalore", "Chennai", "Kolkata", "Hyderabad",
        "Ahmedabad", "Pune", "Jaipur", "Lucknow", "Kanpur", "Nagpur",
        "Indore", "Bhopal", "Visakhapatnam", "Patna", "Vadodara", "Ludhiana",
        "Agra", "Varanasi", "Surat", "Coimbatore", "Kochi", "Thiruvananthapuram",
        "Guwahati", "Chandigarh", "Amritsar", "Shimla", "Dehradun",
        # South Asia - Pakistan
        "Karachi", "Lahore", "Islamabad", "Rawalpindi", "Faisalabad",
        "Multan", "Peshawar", "Quetta",
        # South Asia - Bangladesh
        "Dhaka", "Chittagong", "Khulna", "Rajshahi", "Sylhet",
        # South Asia - Sri Lanka
        "Colombo", "Kandy", "Galle",
        # South Asia - Nepal
        "Kathmandu", "Pokhara",
        # Central Asia
        "Almaty", "Nur-Sultan", "Shymkent",
        "Tashkent", "Samarkand", "Bukhara",
        "Bishkek",
        "Dushanbe",
        "Ashgabat",
        # Middle East
        "Dubai", "Abu Dhabi", "Sharjah",
        "Riyadh", "Jeddah", "Mecca", "Medina", "Dammam",
        "Tehran", "Mashhad", "Isfahan", "Tabriz", "Shiraz",
        "Istanbul", "Ankara", "Izmir", "Bursa", "Antalya", "Adana",
        "Baghdad", "Basra", "Erbil", "Mosul",
        "Tel Aviv", "Jerusalem", "Haifa",
        "Amman", "Zarqa",
        "Beirut", "Tripoli Lebanon",
        "Damascus", "Aleppo",
        "Kuwait City",
        "Doha",
        "Manama",
        "Muscat",
        "Sana'a", "Aden",
    ],
    "OCEANIA": [
        # Australia - East Coast
        "Sydney", "Melbourne", "Brisbane", "Gold Coast", "Cairns",
        "Newcastle", "Wollongong", "Sunshine Coast", "Townsville", "Mackay",
        # Australia - Other
        "Perth", "Adelaide", "Canberra", "Darwin", "Hobart",
        "Geelong", "Ballarat", "Bendigo", "Launceston",
        "Alice Springs", "Broome", "Kalgoorlie",
        "Toowoomba", "Rockhampton", "Bundaberg",
        # New Zealand
        "Auckland", "Wellington", "Christchurch", "Hamilton", "Tauranga",
        "Dunedin", "Napier", "Palmerston North", "Nelson", "Rotorua",
        "Queenstown", "Invercargill",
        # Pacific Islands
        "Suva", "Nadi", "Lautoka",
        "Port Moresby", "Lae", "Mount Hagen",
        "Honolulu", "Hilo",
        "Noumea",
        "Port Vila",
        "Apia",
        "Nuku'alofa",
        "Papeete",
        "Guam",
    ],
}

# City coordinates (latitude, longitude) for realistic tower placement
CITY_COORDINATES = {
    # === NORTH AMERICA ===
    # USA - East Coast
    "New York": (40.7128, -74.0060),
    "Boston": (42.3601, -71.0589),
    "Philadelphia": (39.9526, -75.1652),
    "Washington DC": (38.9072, -77.0369),
    "Miami": (25.7617, -80.1918),
    "Atlanta": (33.7490, -84.3880),
    "Charlotte": (35.2271, -80.8431),
    "Orlando": (28.5383, -81.3792),
    "Tampa": (27.9506, -82.4572),
    # USA - Midwest
    "Chicago": (41.8781, -87.6298),
    "Detroit": (42.3314, -83.0458),
    "Minneapolis": (44.9778, -93.2650),
    "Nashville": (36.1627, -86.7816),
    # USA - South/Central
    "Houston": (29.7604, -95.3698),
    "Dallas": (32.7767, -96.7970),
    "Austin": (30.2672, -97.7431),
    "San Antonio": (29.4241, -98.4936),
    "Denver": (39.7392, -104.9903),
    "Phoenix": (33.4484, -112.0740),
    "Las Vegas": (36.1699, -115.1398),
    # USA - West Coast
    "Los Angeles": (34.0522, -118.2437),
    "San Francisco": (37.7749, -122.4194),
    "San Diego": (32.7157, -117.1611),
    "Seattle": (47.6062, -122.3321),
    "Portland": (45.5152, -122.6784),
    # USA - Rural/Plains States
    "Omaha": (41.2565, -95.9345),
    "Kansas City": (39.0997, -94.5786),
    "Oklahoma City": (35.4676, -97.5164),
    "Tulsa": (36.1540, -95.9928),
    "Wichita": (37.6872, -97.3301),
    "Albuquerque": (35.0844, -106.6504),
    "Salt Lake City": (40.7608, -111.8910),
    "Boise": (43.6150, -116.2023),
    "Billings": (45.7833, -108.5007),
    "Fargo": (46.8772, -96.7898),
    "Des Moines": (41.5868, -93.6250),
    "Little Rock": (34.7465, -92.2896),
    "Memphis": (35.1495, -90.0490),
    "Louisville": (38.2527, -85.7585),
    "Indianapolis": (39.7684, -86.1581),
    "Sioux Falls": (43.5446, -96.7311),
    "Rapid City": (44.0805, -103.2310),
    "Cheyenne": (41.1400, -104.8202),
    "Casper": (42.8666, -106.3131),
    "El Paso": (31.7619, -106.4850),
    "Lubbock": (33.5779, -101.8552),
    "Amarillo": (35.2220, -101.8313),
    "Midland": (31.9973, -102.0779),
    "Spokane": (47.6587, -117.4260),
    "Reno": (39.5296, -119.8138),
    "Tucson": (32.2226, -110.9747),
    "Colorado Springs": (38.8339, -104.8214),
    "Anchorage": (61.2181, -149.9003),
    "Fairbanks": (64.8378, -147.7164),
    # Canada
    "Toronto": (43.6532, -79.3832),
    "Vancouver": (49.2827, -123.1207),
    "Montreal": (45.5017, -73.5673),
    "Calgary": (51.0447, -114.0719),
    "Edmonton": (53.5461, -113.4938),
    "Ottawa": (45.4215, -75.6972),
    "Winnipeg": (49.8951, -97.1384),
    "Saskatoon": (52.1579, -106.6702),
    "Regina": (50.4452, -104.6189),
    "Halifax": (44.6488, -63.5752),
    "St. John's": (47.5615, -52.7126),
    # Mexico
    "Mexico City": (19.4326, -99.1332),
    "Guadalajara": (20.6597, -103.3496),
    "Monterrey": (25.6866, -100.3161),
    "Tijuana": (32.5149, -117.0382),
    "Cancun": (21.1619, -86.8515),

    # === SOUTH AMERICA ===
    # Brazil
    "São Paulo": (-23.5505, -46.6333),
    "Rio de Janeiro": (-22.9068, -43.1729),
    "Brasília": (-15.8267, -47.9218),
    "Salvador": (-12.9714, -38.5014),
    "Fortaleza": (-3.7172, -38.5433),
    "Belo Horizonte": (-19.9167, -43.9345),
    "Manaus": (-3.1190, -60.0217),
    "Curitiba": (-25.4290, -49.2671),
    "Recife": (-8.0476, -34.8770),
    "Porto Alegre": (-30.0346, -51.2177),
    # Argentina
    "Buenos Aires": (-34.6037, -58.3816),
    "Córdoba": (-31.4201, -64.1888),
    "Rosario": (-32.9468, -60.6393),
    "Mendoza": (-32.8895, -68.8458),
    # Other South American cities
    "Lima": (-12.0464, -77.0428),
    "Bogotá": (4.7110, -74.0721),
    "Santiago": (-33.4489, -70.6693),
    "Caracas": (10.4806, -66.9036),
    "Quito": (-0.1807, -78.4678),
    "Medellín": (6.2442, -75.5812),
    "Cali": (3.4516, -76.5320),
    "Montevideo": (-34.9011, -56.1645),
    "Asunción": (-25.2637, -57.5759),
    "La Paz": (-16.5000, -68.1500),
    "Guayaquil": (-2.1710, -79.9224),

    # === EUROPE ===
    # UK & Ireland
    "London": (51.5074, -0.1278),
    "Manchester": (53.4808, -2.2426),
    "Birmingham": (52.4862, -1.8904),
    "Edinburgh": (55.9533, -3.1883),
    "Glasgow": (55.8642, -4.2518),
    "Dublin": (53.3498, -6.2603),
    "Cork": (51.8985, -8.4756),
    "Galway": (53.2707, -9.0568),
    "Limerick": (52.6638, -8.6267),
    # France
    "Paris": (48.8566, 2.3522),
    "Lyon": (45.7640, 4.8357),
    "Marseille": (43.2965, 5.3698),
    # Germany
    "Berlin": (52.5200, 13.4050),
    "Munich": (48.1351, 11.5820),
    "Frankfurt": (50.1109, 8.6821),
    "Hamburg": (53.5511, 9.9937),
    "Cologne": (50.9375, 6.9603),
    # Benelux & Switzerland
    "Amsterdam": (52.3676, 4.9041),
    "Brussels": (50.8503, 4.3517),
    "Zurich": (47.3769, 8.5417),
    "Geneva": (46.2044, 6.1432),
    # Spain & Portugal
    "Madrid": (40.4168, -3.7038),
    "Barcelona": (41.3851, 2.1734),
    "Valencia": (39.4699, -0.3763),
    "Seville": (37.3891, -5.9845),
    "Lisbon": (38.7223, -9.1393),
    "Porto": (41.1579, -8.6291),
    # Italy & Greece
    "Rome": (41.9028, 12.4964),
    "Milan": (45.4642, 9.1900),
    "Naples": (40.8518, 14.2681),
    "Athens": (37.9838, 23.7275),
    # Nordic
    "Stockholm": (59.3293, 18.0686),
    "Oslo": (59.9139, 10.7522),
    "Copenhagen": (55.6761, 12.5683),
    "Helsinki": (60.1699, 24.9384),
    # Central/Eastern Europe
    "Vienna": (48.2082, 16.3738),
    "Prague": (50.0755, 14.4378),
    "Warsaw": (52.2297, 21.0122),
    "Budapest": (47.4979, 19.0402),
    "Bucharest": (44.4268, 26.1025),
    "Sofia": (42.6977, 23.3219),

    # === AFRICA ===
    # North Africa - Egypt
    "Cairo": (30.0444, 31.2357),
    "Alexandria": (31.2001, 29.9187),
    "Giza": (30.0131, 31.2089),
    "Luxor": (25.6872, 32.6396),
    "Aswan": (24.0889, 32.8998),
    # North Africa - Morocco
    "Casablanca": (33.5731, -7.5898),
    "Rabat": (34.0209, -6.8416),
    "Marrakech": (31.6295, -7.9811),
    "Fes": (34.0181, -5.0078),
    "Tangier": (35.7595, -5.8340),
    # North Africa - Tunisia
    "Tunis": (36.8065, 10.1815),
    "Sfax": (34.7406, 10.7603),
    "Sousse": (35.8254, 10.6084),
    # North Africa - Algeria
    "Algiers": (36.7538, 3.0588),
    "Oran": (35.6969, -0.6331),
    "Constantine": (36.3650, 6.6147),
    # North Africa - Libya
    "Tripoli": (32.8872, 13.1913),
    "Benghazi": (32.1194, 20.0868),
    "Misrata": (32.3754, 15.0925),
    # West Africa - Nigeria
    "Lagos": (6.5244, 3.3792),
    "Abuja": (9.0765, 7.3986),
    "Kano": (12.0022, 8.5920),
    "Ibadan": (7.3775, 3.9470),
    "Port Harcourt": (4.8156, 7.0498),
    # West Africa - Ghana
    "Accra": (5.6037, -0.1870),
    "Kumasi": (6.6885, -1.6244),
    "Tamale": (9.4008, -0.8393),
    # West Africa - Ivory Coast
    "Abidjan": (5.3600, -4.0083),
    "Bouaké": (7.6906, -5.0091),
    "Yamoussoukro": (6.8276, -5.2893),
    # West Africa - Senegal
    "Dakar": (14.7167, -17.4677),
    "Thiès": (14.7886, -16.9260),
    "Saint-Louis": (16.0179, -16.4897),
    # West Africa - Mali
    "Bamako": (12.6392, -8.0029),
    "Sikasso": (11.3175, -5.6664),
    # West Africa - Burkina Faso
    "Ouagadougou": (12.3714, -1.5197),
    "Bobo-Dioulasso": (11.1771, -4.2979),
    # West Africa - Niger
    "Niamey": (13.5137, 2.1098),
    "Zinder": (13.8053, 8.9880),
    # West Africa - Guinea
    "Conakry": (9.6412, -13.5784),
    "Nzérékoré": (7.7562, -8.8179),
    # West Africa - Sierra Leone
    "Freetown": (8.4657, -13.2317),
    "Bo": (7.9647, -11.7383),
    # West Africa - Liberia
    "Monrovia": (6.3156, -10.8074),
    # East Africa - Kenya
    "Nairobi": (-1.2921, 36.8219),
    "Mombasa": (-4.0435, 39.6682),
    "Kisumu": (-0.1022, 34.7617),
    "Nakuru": (-0.3031, 36.0800),
    # East Africa - Ethiopia
    "Addis Ababa": (8.9806, 38.7578),
    "Dire Dawa": (9.6009, 41.8501),
    "Mekelle": (13.4967, 39.4753),
    "Gondar": (12.6030, 37.4521),
    # East Africa - Tanzania
    "Dar es Salaam": (-6.7924, 39.2083),
    "Dodoma": (-6.1630, 35.7516),
    "Mwanza": (-2.5164, 32.9175),
    "Arusha": (-3.3869, 36.6830),
    "Zanzibar": (-6.1659, 39.2026),
    # East Africa - Uganda
    "Kampala": (0.3476, 32.5825),
    "Entebbe": (0.0512, 32.4637),
    "Gulu": (2.7747, 32.2990),
    # East Africa - Rwanda
    "Kigali": (-1.9403, 30.0587),
    "Butare": (-2.5967, 29.7394),
    # East Africa - Burundi
    "Bujumbura": (-3.3822, 29.3644),
    # East Africa - Somalia
    "Mogadishu": (2.0469, 45.3182),
    "Hargeisa": (9.5600, 44.0650),
    # East Africa - Djibouti
    "Djibouti City": (11.5886, 43.1456),
    # East Africa - Eritrea
    "Asmara": (15.3229, 38.9251),
    # Central Africa - DRC
    "Kinshasa": (-4.4419, 15.2663),
    "Lubumbashi": (-11.6876, 27.5026),
    "Mbuji-Mayi": (-6.1500, 23.6000),
    "Kisangani": (0.5153, 25.1910),
    "Goma": (-1.6771, 29.2285),
    # Central Africa - Congo
    "Brazzaville": (-4.2634, 15.2429),
    "Pointe-Noire": (-4.7692, 11.8664),
    # Central Africa - Cameroon
    "Douala": (4.0511, 9.7679),
    "Yaoundé": (3.8480, 11.5021),
    "Garoua": (9.3000, 13.4000),
    "Bamenda": (5.9527, 10.1582),
    # Central Africa - Gabon
    "Libreville": (0.4162, 9.4673),
    "Port-Gentil": (-0.7193, 8.7815),
    # Central Africa - CAR
    "Bangui": (4.3947, 18.5582),
    # Central Africa - Chad
    "N'Djamena": (12.1348, 15.0557),
    "Moundou": (8.5667, 16.0833),
    # Central Africa - Equatorial Guinea
    "Malabo": (3.7500, 8.7833),
    "Bata": (1.8639, 9.7658),
    # Southern Africa - South Africa
    "Johannesburg": (-26.2041, 28.0473),
    "Cape Town": (-33.9249, 18.4241),
    "Durban": (-29.8587, 31.0218),
    "Pretoria": (-25.7461, 28.1881),
    "Port Elizabeth": (-33.9608, 25.6022),
    "Bloemfontein": (-29.0852, 26.1596),
    "East London": (-33.0153, 27.9116),
    "Polokwane": (-23.9045, 29.4688),
    "Nelspruit": (-25.4753, 30.9694),
    "Kimberley": (-28.7323, 24.7623),
    # Southern Africa - Zimbabwe
    "Harare": (-17.8252, 31.0335),
    "Bulawayo": (-20.1325, 28.6266),
    "Mutare": (-18.9707, 32.6709),
    # Southern Africa - Zambia
    "Lusaka": (-15.3875, 28.3228),
    "Kitwe": (-12.8024, 28.2132),
    "Ndola": (-12.9587, 28.6366),
    "Livingstone": (-17.8419, 25.8601),
    # Southern Africa - Malawi
    "Lilongwe": (-13.9626, 33.7741),
    "Blantyre": (-15.7861, 35.0058),
    # Southern Africa - Mozambique
    "Maputo": (-25.9692, 32.5732),
    "Beira": (-19.8436, 34.8389),
    "Nampula": (-15.1165, 39.2666),
    # Southern Africa - Angola
    "Luanda": (-8.8390, 13.2894),
    "Huambo": (-12.7761, 15.7392),
    "Lobito": (-12.3644, 13.5361),
    "Benguela": (-12.5763, 13.4055),
    # Southern Africa - Namibia
    "Windhoek": (-22.5609, 17.0658),
    "Walvis Bay": (-22.9575, 14.5053),
    # Southern Africa - Botswana
    "Gaborone": (-24.6282, 25.9231),
    "Francistown": (-21.1661, 27.5166),
    # Southern Africa - Lesotho
    "Maseru": (-29.3167, 27.4833),
    # Southern Africa - Eswatini
    "Mbabane": (-26.3054, 31.1367),
    # Southern Africa - Madagascar
    "Antananarivo": (-18.8792, 47.5079),
    "Toamasina": (-18.1492, 49.4023),
    "Antsirabe": (-19.8659, 47.0333),
    # Southern Africa - Mauritius
    "Port Louis": (-20.1609, 57.5012),

    # === ASIA ===
    # Japan
    "Tokyo": (35.6762, 139.6503),
    "Osaka": (34.6937, 135.5023),
    "Yokohama": (35.4437, 139.6380),
    "Nagoya": (35.1815, 136.9066),
    "Sapporo": (43.0618, 141.3545),
    "Fukuoka": (33.5904, 130.4017),
    "Kobe": (34.6901, 135.1956),
    "Kyoto": (35.0116, 135.7681),
    "Kawasaki": (35.5309, 139.7030),
    "Hiroshima": (34.3853, 132.4553),
    "Sendai": (38.2682, 140.8694),
    "Naha": (26.2124, 127.6809),
    # China
    "Beijing": (39.9042, 116.4074),
    "Shanghai": (31.2304, 121.4737),
    "Guangzhou": (23.1291, 113.2644),
    "Shenzhen": (22.5431, 114.0579),
    "Chengdu": (30.5728, 104.0668),
    "Chongqing": (29.4316, 106.9123),
    "Tianjin": (39.3434, 117.3616),
    "Wuhan": (30.5928, 114.3055),
    "Xi'an": (34.3416, 108.9398),
    "Hangzhou": (30.2741, 120.1551),
    "Nanjing": (32.0603, 118.7969),
    "Shenyang": (41.8057, 123.4315),
    "Harbin": (45.8038, 126.5350),
    "Dalian": (38.9140, 121.6147),
    "Qingdao": (36.0671, 120.3826),
    "Zhengzhou": (34.7466, 113.6253),
    "Kunming": (25.0389, 102.7183),
    "Changsha": (28.2282, 112.9388),
    "Xiamen": (24.4798, 118.0894),
    "Fuzhou": (26.0745, 119.2965),
    "Nanning": (22.8170, 108.3665),
    "Guiyang": (26.6470, 106.6302),
    "Lanzhou": (36.0611, 103.8343),
    "Urumqi": (43.8256, 87.6168),
    "Hong Kong": (22.3193, 114.1694),
    "Macau": (22.1987, 113.5439),
    # Korea
    "Seoul": (37.5665, 126.9780),
    "Busan": (35.1796, 129.0756),
    "Incheon": (37.4563, 126.7052),
    "Daegu": (35.8714, 128.6014),
    "Daejeon": (36.3504, 127.3845),
    "Gwangju": (35.1595, 126.8526),
    # Taiwan
    "Taipei": (25.0330, 121.5654),
    "Kaohsiung": (22.6273, 120.3014),
    "Taichung": (24.1477, 120.6736),
    "Tainan": (22.9999, 120.2269),
    # Southeast Asia - Singapore
    "Singapore": (1.3521, 103.8198),
    # Southeast Asia - Thailand
    "Bangkok": (13.7563, 100.5018),
    "Chiang Mai": (18.7883, 98.9853),
    "Phuket": (7.8804, 98.3923),
    "Pattaya": (12.9236, 100.8825),
    "Hat Yai": (7.0086, 100.4747),
    # Southeast Asia - Indonesia
    "Jakarta": (-6.2088, 106.8456),
    "Surabaya": (-7.2575, 112.7521),
    "Bandung": (-6.9175, 107.6191),
    "Medan": (3.5952, 98.6722),
    "Semarang": (-6.9666, 110.4196),
    "Makassar": (-5.1477, 119.4327),
    "Denpasar": (-8.6705, 115.2126),
    "Palembang": (-2.9761, 104.7754),
    "Yogyakarta": (-7.7956, 110.3695),
    # Southeast Asia - Philippines
    "Manila": (14.5995, 120.9842),
    "Cebu": (10.3157, 123.8854),
    "Davao": (7.1907, 125.4553),
    "Quezon City": (14.6760, 121.0437),
    # Southeast Asia - Vietnam
    "Ho Chi Minh City": (10.8231, 106.6297),
    "Hanoi": (21.0285, 105.8542),
    "Da Nang": (16.0544, 108.2022),
    "Hai Phong": (20.8449, 106.6881),
    "Can Tho": (10.0452, 105.7469),
    # Southeast Asia - Malaysia
    "Kuala Lumpur": (3.1390, 101.6869),
    "George Town": (5.4141, 100.3288),
    "Johor Bahru": (1.4927, 103.7414),
    "Ipoh": (4.5975, 101.0901),
    "Kuching": (1.5535, 110.3593),
    # Southeast Asia - Myanmar
    "Yangon": (16.8661, 96.1951),
    "Mandalay": (21.9588, 96.0891),
    "Naypyidaw": (19.7633, 96.0785),
    # Southeast Asia - Cambodia
    "Phnom Penh": (11.5564, 104.9282),
    "Siem Reap": (13.3671, 103.8448),
    # Southeast Asia - Laos
    "Vientiane": (17.9757, 102.6331),
    "Luang Prabang": (19.8833, 102.1333),
    # South Asia - India
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Bangalore": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    "Hyderabad": (17.3850, 78.4867),
    "Ahmedabad": (23.0225, 72.5714),
    "Pune": (18.5204, 73.8567),
    "Jaipur": (26.9124, 75.7873),
    "Lucknow": (26.8467, 80.9462),
    "Kanpur": (26.4499, 80.3319),
    "Nagpur": (21.1458, 79.0882),
    "Indore": (22.7196, 75.8577),
    "Bhopal": (23.2599, 77.4126),
    "Visakhapatnam": (17.6868, 83.2185),
    "Patna": (25.5941, 85.1376),
    "Vadodara": (22.3072, 73.1812),
    "Ludhiana": (30.9010, 75.8573),
    "Agra": (27.1767, 78.0081),
    "Varanasi": (25.3176, 82.9739),
    "Surat": (21.1702, 72.8311),
    "Coimbatore": (11.0168, 76.9558),
    "Kochi": (9.9312, 76.2673),
    "Thiruvananthapuram": (8.5241, 76.9366),
    "Guwahati": (26.1445, 91.7362),
    "Chandigarh": (30.7333, 76.7794),
    "Amritsar": (31.6340, 74.8723),
    "Shimla": (31.1048, 77.1734),
    "Dehradun": (30.3165, 78.0322),
    # South Asia - Pakistan
    "Karachi": (24.8607, 67.0011),
    "Lahore": (31.5204, 74.3587),
    "Islamabad": (33.6844, 73.0479),
    "Rawalpindi": (33.5651, 73.0169),
    "Faisalabad": (31.4504, 73.1350),
    "Multan": (30.1575, 71.5249),
    "Peshawar": (34.0151, 71.5249),
    "Quetta": (30.1798, 66.9750),
    # South Asia - Bangladesh
    "Dhaka": (23.8103, 90.4125),
    "Chittagong": (22.3569, 91.7832),
    "Khulna": (22.8456, 89.5403),
    "Rajshahi": (24.3745, 88.6042),
    "Sylhet": (24.8949, 91.8687),
    # South Asia - Sri Lanka
    "Colombo": (6.9271, 79.8612),
    "Kandy": (7.2906, 80.6337),
    "Galle": (6.0535, 80.2210),
    # South Asia - Nepal
    "Kathmandu": (27.7172, 85.3240),
    "Pokhara": (28.2096, 83.9856),
    # Central Asia
    "Almaty": (43.2220, 76.8512),
    "Nur-Sultan": (51.1694, 71.4491),
    "Shymkent": (42.3417, 69.5967),
    "Tashkent": (41.2995, 69.2401),
    "Samarkand": (39.6270, 66.9750),
    "Bukhara": (39.7747, 64.4286),
    "Bishkek": (42.8746, 74.5698),
    "Dushanbe": (38.5598, 68.7740),
    "Ashgabat": (37.9601, 58.3261),
    # Middle East - UAE
    "Dubai": (25.2048, 55.2708),
    "Abu Dhabi": (24.4539, 54.3773),
    "Sharjah": (25.3463, 55.4209),
    # Middle East - Saudi Arabia
    "Riyadh": (24.7136, 46.6753),
    "Jeddah": (21.4858, 39.1925),
    "Mecca": (21.3891, 39.8579),
    "Medina": (24.5247, 39.5692),
    "Dammam": (26.4207, 50.0888),
    # Middle East - Iran
    "Tehran": (35.6892, 51.3890),
    "Mashhad": (36.2605, 59.6168),
    "Isfahan": (32.6546, 51.6680),
    "Tabriz": (38.0800, 46.2919),
    "Shiraz": (29.5918, 52.5837),
    # Middle East - Turkey
    "Istanbul": (41.0082, 28.9784),
    "Ankara": (39.9334, 32.8597),
    "Izmir": (38.4192, 27.1287),
    "Bursa": (40.1826, 29.0665),
    "Antalya": (36.8969, 30.7133),
    "Adana": (37.0000, 35.3213),
    # Middle East - Iraq
    "Baghdad": (33.3152, 44.3661),
    "Basra": (30.5085, 47.7804),
    "Erbil": (36.1901, 44.0091),
    "Mosul": (36.3350, 43.1189),
    # Middle East - Israel
    "Tel Aviv": (32.0853, 34.7818),
    "Jerusalem": (31.7683, 35.2137),
    "Haifa": (32.7940, 34.9896),
    # Middle East - Jordan
    "Amman": (31.9454, 35.9284),
    "Zarqa": (32.0728, 36.0880),
    # Middle East - Lebanon
    "Beirut": (33.8938, 35.5018),
    "Tripoli Lebanon": (34.4333, 35.8333),
    # Middle East - Syria
    "Damascus": (33.5138, 36.2765),
    "Aleppo": (36.2021, 37.1343),
    # Middle East - Kuwait
    "Kuwait City": (29.3759, 47.9774),
    # Middle East - Qatar
    "Doha": (25.2854, 51.5310),
    # Middle East - Bahrain
    "Manama": (26.2285, 50.5860),
    # Middle East - Oman
    "Muscat": (23.5880, 58.3829),
    # Middle East - Yemen
    "Sana'a": (15.3694, 44.1910),
    "Aden": (12.7855, 45.0187),

    # === OCEANIA ===
    # Australia - East Coast
    "Sydney": (-33.8688, 151.2093),
    "Melbourne": (-37.8136, 144.9631),
    "Brisbane": (-27.4698, 153.0251),
    "Gold Coast": (-28.0167, 153.4000),
    "Cairns": (-16.9186, 145.7781),
    "Newcastle": (-32.9283, 151.7817),
    "Wollongong": (-34.4278, 150.8931),
    "Sunshine Coast": (-26.6500, 153.0667),
    "Townsville": (-19.2590, 146.8169),
    "Mackay": (-21.1411, 149.1861),
    # Australia - Other
    "Perth": (-31.9505, 115.8605),
    "Adelaide": (-34.9285, 138.6007),
    "Canberra": (-35.2809, 149.1300),
    "Darwin": (-12.4634, 130.8456),
    "Hobart": (-42.8821, 147.3272),
    "Geelong": (-38.1499, 144.3617),
    "Ballarat": (-37.5622, 143.8503),
    "Bendigo": (-36.7570, 144.2794),
    "Launceston": (-41.4332, 147.1441),
    "Alice Springs": (-23.6980, 133.8807),
    "Broome": (-17.9614, 122.2359),
    "Kalgoorlie": (-30.7490, 121.4660),
    "Toowoomba": (-27.5598, 151.9507),
    "Rockhampton": (-23.3791, 150.5100),
    "Bundaberg": (-24.8661, 152.3489),
    # New Zealand
    "Auckland": (-36.8509, 174.7645),
    "Wellington": (-41.2866, 174.7756),
    "Christchurch": (-43.5321, 172.6362),
    "Hamilton": (-37.7870, 175.2793),
    "Tauranga": (-37.6878, 176.1651),
    "Dunedin": (-45.8788, 170.5028),
    "Napier": (-39.4928, 176.9120),
    "Palmerston North": (-40.3523, 175.6082),
    "Nelson": (-41.2706, 173.2840),
    "Rotorua": (-38.1368, 176.2497),
    "Queenstown": (-45.0312, 168.6626),
    "Invercargill": (-46.4132, 168.3538),
    # Pacific Islands
    "Suva": (-18.1416, 178.4419),
    "Nadi": (-17.7765, 177.4356),
    "Lautoka": (-17.6169, 177.4508),
    "Port Moresby": (-9.4438, 147.1803),
    "Lae": (-6.7228, 147.0026),
    "Mount Hagen": (-5.8569, 144.2144),
    "Honolulu": (21.3069, -157.8583),
    "Hilo": (19.7074, -155.0847),
    "Noumea": (-22.2763, 166.4572),
    "Port Vila": (-17.7333, 168.3167),
    "Apia": (-13.8333, -171.7500),
    "Nuku'alofa": (-21.2114, -175.1998),
    "Papeete": (-17.5516, -149.5585),
    "Guam": (13.4443, 144.7937),
}

# Coastal city bias - (lat_bias, lng_bias) to push towers inland
# Positive lat_bias = push north, negative = push south
# Positive lng_bias = push east, negative = push west
COASTAL_CITY_BIAS = {
    # === NORTH AMERICA ===
    # East Coast (push west/inland)
    "New York": (0, -1),
    "Miami": (1, -1),
    "Boston": (0, -1),
    "Philadelphia": (0, -1),
    "Washington DC": (0, -1),
    "Atlanta": (0.5, 0),
    "Charlotte": (0, 0),
    "Tampa": (1, 1),
    "Orlando": (0, -0.5),
    "Jacksonville": (0, -1),
    "Charleston": (0, -1),
    "Savannah": (0, -1),
    # West Coast (push east/inland)
    "San Francisco": (0.5, 1),
    "Los Angeles": (1, 1),
    "Seattle": (0.5, 1),
    "San Diego": (1, 1),
    "Portland": (0.5, 1),
    "Vancouver": (0.5, 1),
    # Gulf Coast
    "Houston": (1, 0),
    "New Orleans": (1, 0),
    # Great Lakes
    "Chicago": (0, -0.5),
    "Detroit": (0, 0.5),
    "Toronto": (1, 0),

    # === SOUTH AMERICA ===
    "Rio de Janeiro": (0, -1),
    "Buenos Aires": (1, -1),
    "São Paulo": (1, 0),
    "Salvador": (0, -1),
    "Fortaleza": (0, -1),
    "Recife": (0, -1),
    "Lima": (1, 1),
    "Santiago": (1, 0),
    "Montevideo": (1, -1),
    "Caracas": (1, 0),
    "Guayaquil": (1, 1),

    # === EUROPE ===
    "London": (0, 0),
    "Barcelona": (1, 0),
    "Lisbon": (1, 1),
    "Valencia": (1, 0),
    "Marseille": (1, 0),
    "Nice": (1, 0),
    "Naples": (1, 0),
    "Athens": (1, 0),
    "Istanbul": (0, -0.5),
    "Dublin": (0.5, 1),
    "Cork": (0.5, 1),       # Ireland - ocean is W/S
    "Galway": (0.5, 1),     # Ireland - ocean is W
    "Limerick": (0.5, 1),   # Ireland - estuary is W
    "Glasgow": (0.5, 1),
    "Amsterdam": (0.5, 1),
    "Copenhagen": (0, -0.5),
    "Stockholm": (0, -0.5),
    "Helsinki": (0, -0.5),
    "Oslo": (0.5, 1),

    # === AFRICA ===
    "Lagos": (1, 0),
    "Dakar": (1, 1),
    "Accra": (1, 0),
    "Abidjan": (1, 0),
    "Cape Town": (-1, 1),
    "Durban": (-0.5, -1),
    "Mombasa": (0, -1),
    "Dar es Salaam": (0, -1),
    "Alexandria": (1, 0),
    "Casablanca": (1, 1),
    "Tangier": (1, 1),
    "Tunis": (1, 0),
    "Tripoli": (1, 0),
    "Luanda": (1, 1),
    "Maputo": (0, -1),

    # === ASIA ===
    "Tokyo": (0.5, -1),
    "Osaka": (0.5, 0),
    "Yokohama": (0.5, -1),
    "Hong Kong": (1, 0),
    "Singapore": (1, 0),
    "Mumbai": (1, 1),
    "Shanghai": (0.5, -1),
    "Seoul": (0.5, 0),
    "Busan": (1, 0),
    "Bangkok": (1, 0),
    "Ho Chi Minh City": (1, -0.5),
    "Manila": (1, 0),
    "Jakarta": (1, 0),
    "Kuala Lumpur": (1, 0),
    "Chennai": (1, -1),
    "Kolkata": (1, 0),
    "Karachi": (1, 1),
    "Dubai": (0.5, -1),
    "Tel Aviv": (1, 1),
    "Haifa": (1, 1),
    "Beirut": (1, 1),
    "Jeddah": (1, 1),

    # === OCEANIA ===
    "Sydney": (-0.5, -1),
    "Melbourne": (1, 0),
    "Brisbane": (-0.5, -1),
    "Perth": (0.5, 1),
    "Adelaide": (1, 0),
    "Gold Coast": (-0.5, -1),
    "Auckland": (0, -0.5),
    "Wellington": (1, 0),
    "Suva": (0, 0),
    "Honolulu": (0.5, 0.5),
    "Guam": (0, 0),
}

# Coastal city safe angles - (min_angle, max_angle) in radians for INLAND directions only
# Angle reference: 0=East, π/2=North, π=West, 3π/2=South
# This restricts tower placement to only go inland, preventing ocean placement
import math
PI = math.pi
COASTAL_CITY_ANGLES = {
    # === NORTH AMERICA ===
    # West Coast - only allow East/Northeast/North (inland) - avoid going South into ocean
    # cos(angle) = latitude change, sin(angle) = longitude change
    # angle 0 = East (+lng), PI/2 = North (+lat), PI = West (-lng), 3PI/2 = South (-lat)
    "San Francisco": (5.5, 7.5),      # NE to E (wrap around) - ocean is W/SW
    "Los Angeles": (5.8, 7.8),        # N to E (wrap around) - ocean is W/SW, don't go south!
    "San Diego": (5.5, 7.5),          # NE to E - ocean is W/SW
    "Seattle": (5.0, 7.5),            # N to E - Puget Sound is W
    "Portland": (5.5, 7.0),           # NE to E - ocean far west
    "Vancouver": (5.0, 7.2),          # N to E - ocean is W

    # East Coast - only allow West/Southwest/Northwest (inland) - NO EAST/SE
    "New York": (2.2, 3.8),           # NW to W only (ocean is E/SE) - tighter to prevent Atlantic drift
    "Boston": (2.8, 3.5),             # strict W only (ocean is E/SE) - no south at all!
    "Miami": (1.5, 2.8),              # N to NW only (ocean E/SE/S) - strict northward to avoid Keys/Cuba
    "Philadelphia": (2.0, 4.2),       # NW to SW
    "Washington DC": (1.8, 4.2),      # NW to SW
    "Jacksonville": (2.0, 4.0),       # NW to SW (ocean is E)
    "Charleston": (2.2, 4.2),         # NW to SW
    "Savannah": (2.2, 4.2),           # NW to SW

    # Florida - ocean on multiple sides
    "Tampa": (0.8, 3.5),              # N to W (ocean S and W)
    "Orlando": (0.5, 4.0),            # NE to SW (mostly inland)

    # Gulf Coast - ocean to South - need to avoid going south (angle ~4.7)
    "Houston": (5.5, 8.0),            # NW to NE (wrap around) - Gulf is S
    "New Orleans": (5.5, 8.0),        # NW to NE (wrap around) - Gulf is S
    "San Antonio": (0.0, 2*PI),       # Inland city, all directions OK
    "Cancun": (2.3, 3.0),             # NW to W only (Caribbean E/SE, Gulf N) - strict westward, no south
    "Monterrey": (0.0, 2*PI),         # Inland
    "Mexico City": (5.5, 7.8),        # N to NE (wrap around) - tighter to avoid south into Guerrero coast
    "Guadalajara": (5.0, 8.5),        # NW to NE (wrap around) - Pacific coast is SW, don't go south!
    "Tijuana": (5.5, 7.5),            # NW to E (wrap around) - Pacific coast, no south!

    # Great Lakes
    "Chicago": (PI, 2*PI),            # W to E going south (lake is E/NE)
    "Detroit": (2.5, 5.5),            # W to SE (lake is N/E)
    "Toronto": (2.0, 5.0),            # W to S (lake is S)

    # Canada East Coast
    "Montreal": (0.0, 2*PI),          # Inland
    "Ottawa": (0.0, 2*PI),            # Inland
    "Halifax": (2.0, 4.5),            # W to S

    # === SOUTH AMERICA ===
    "Rio de Janeiro": (1.8, 4.5),     # W to S (ocean is E)
    "Buenos Aires": (1.0, 3.5),       # N to W (ocean is E)
    "São Paulo": (0.0, 2*PI),         # Inland enough
    "Lima": (0.0, 2.5),               # E to NW (ocean is W)
    "Santiago": (0.0, 2*PI),          # Inland
    "Salvador": (1.8, 4.5),           # W to S
    "Fortaleza": (1.5, 4.5),          # NW to S
    "Recife": (1.8, 4.5),             # W to S
    "Montevideo": (0.8, 3.5),         # N to W
    "Caracas": (0.0, 2.5),            # E to NW (ocean is N)
    "Guayaquil": (0.0, 2.5),          # E to NW

    # === EUROPE ===
    "Lisbon": (0.0, 2.5),             # E to NW (ocean is W)
    "Barcelona": (0.8, 4.0),          # N to SW (sea is E)
    "Valencia": (1.0, 4.0),           # N to SW (sea is E)
    "Marseille": (0.5, 3.5),          # NE to W (sea is S)
    "Nice": (0.5, 3.5),               # NE to W
    "Naples": (0.5, 3.5),             # NE to W (sea is W)
    "Athens": (0.5, 3.5),             # NE to W (sea surrounds)
    "Dublin": (0.0, 2.5),             # E to NW (ocean is W)
    "Cork": (0.0, 2.5),               # E to NW (ocean is S/W)
    "Galway": (0.0, 2.0),             # E to N (ocean is W)
    "Limerick": (0.0, 2.5),           # E to NW (Shannon estuary is W)
    "Glasgow": (0.0, 2.5),            # E to NW
    "Amsterdam": (0.5, 3.5),          # NE to W (sea is NW)
    "Copenhagen": (0.5, 3.5),         # NE to W
    "Stockholm": (1.0, 4.0),          # N to SW (sea is E)
    "Helsinki": (1.0, 4.0),           # N to SW
    "Oslo": (0.0, 2.5),               # E to NW
    "Istanbul": (0.5, 3.5),           # NE to W (sea on multiple sides)

    # === AFRICA ===
    "Lagos": (0.5, 3.0),              # NE to W (ocean is S)
    "Dakar": (0.0, 2.5),              # E to NW (ocean is W)
    "Accra": (0.5, 3.0),              # NE to W (ocean is S)
    "Abidjan": (0.5, 3.0),            # NE to W
    "Cape Town": (0.0, 2.5),          # E to NW (ocean is W/S)
    "Durban": (1.5, 4.5),             # NW to S (ocean is E)
    "Mombasa": (1.5, 4.5),            # NW to S (ocean is E)
    "Dar es Salaam": (1.5, 4.5),      # NW to S
    "Alexandria": (0.5, 3.5),         # NE to W (sea is N)
    "Casablanca": (0.0, 2.5),         # E to NW (ocean is W)
    "Tangier": (0.5, 3.5),            # NE to W
    "Tunis": (1.0, 4.0),              # N to SW (sea is N/E)
    "Tripoli": (0.5, 3.5),            # NE to W (sea is N)
    "Luanda": (0.0, 2.5),             # E to NW (ocean is W)
    "Maputo": (1.5, 4.5),             # NW to S (ocean is E)

    # === ASIA ===
    # Japan - ocean to the east/south generally - TIGHTENED
    "Tokyo": (2.5, 3.8),              # Strictly W (Tokyo Bay is E) - tighter
    "Osaka": (0.5, 3.5),              # NE to W (Osaka Bay is S)
    "Yokohama": (2.5, 3.8),           # Strictly W (Tokyo Bay is E) - tighter
    "Nagoya": (0.5, 3.5),             # NE to W (Ise Bay is S)
    "Fukuoka": (0.5, 3.5),            # NE to W (sea is N/W)
    "Kobe": (0.5, 3.5),               # NE to W (Osaka Bay is S)
    "Hiroshima": (0.5, 3.5),          # NE to W (Inland Sea is S)
    "Sendai": (2.5, 3.8),             # Strictly W (Pacific is E) - tighter
    "Sapporo": (0.5, 3.5),            # NE to W (sea is W)
    "Kawasaki": (2.5, 3.8),           # Strictly W (Tokyo Bay is E) - tighter
    "Naha": (0.5, 3.5),               # Island - handled via ISLAND_CITIES

    # China coastal - TIGHTENED for Shanghai/Shenzhen
    "Shanghai": (2.5, 3.8),           # Strictly W (East China Sea is E) - tighter
    "Guangzhou": (0.8, 2.5),          # N to NW (Pearl River Delta/South China Sea is S) - tighter
    "Shenzhen": (0.8, 2.5),           # N to NW (South China Sea is S) - tighter
    "Hong Kong": (0.8, 2.5),          # N to NW (sea is S) - tighter
    "Tianjin": (2.5, 3.8),            # Strictly W (Bohai Sea is E) - tighter
    "Dalian": (2.5, 3.8),             # Strictly W (Yellow Sea is E/S) - tighter
    "Qingdao": (2.5, 3.8),            # Strictly W (Yellow Sea is E/S) - tighter
    "Xiamen": (2.5, 3.8),             # Strictly W (Taiwan Strait is E) - tighter
    "Fuzhou": (2.5, 3.8),             # Strictly W (Taiwan Strait is E) - tighter
    "Nanning": (0.5, 3.5),            # NE to W (Gulf of Tonkin is S)
    "Hangzhou": (2.5, 3.8),           # Strictly W (Hangzhou Bay is E) - tighter
    "Macau": (0.8, 2.5),              # N to NW (sea is S) - also in ISLAND_CITIES, tighter

    # Korea - TIGHTENED
    "Seoul": (0.5, 3.5),              # NE to W (Yellow Sea is W)
    "Busan": (2.5, 3.8),              # Strictly W (Korea Strait is S/E) - tighter
    "Incheon": (0.0, 2.5),            # E to NW (Yellow Sea is W) - tighter, go inland (east)

    # Taiwan
    "Taipei": (1.5, 4.5),             # NW to S (Pacific is E)
    "Kaohsiung": (0.5, 3.5),          # NE to W (Taiwan Strait is W)
    "Taichung": (1.5, 4.5),           # NW to S (Taiwan Strait is W)
    "Tainan": (0.5, 3.5),             # NE to W (Taiwan Strait is W)

    # Southeast Asia - Thailand - TIGHTENED Bangkok
    "Bangkok": (0.8, 2.5),            # N to NW (Gulf of Thailand is S) - tighter, avoid going south
    "Phuket": (0.5, 3.5),             # Island - NE to W (Andaman Sea is W)
    "Pattaya": (0.8, 2.5),            # N to NW (Gulf of Thailand is E) - tighter
    "Hat Yai": (0.8, 2.5),            # N to NW (Gulf of Thailand is E) - tighter

    # Southeast Asia - Vietnam
    "Ho Chi Minh City": (1.5, 4.5),   # NW to S (South China Sea is S/E)
    "Da Nang": (1.5, 4.5),            # NW to S (South China Sea is E)
    "Hanoi": (0.5, 3.5),              # Inland but near coast
    "Hai Phong": (1.5, 4.5),          # NW to S (Gulf of Tonkin is E)
    "Can Tho": (0.5, 3.5),            # NE to W (Mekong Delta, sea is S)

    # Southeast Asia - Indonesia (archipelago - many need island treatment)
    "Jakarta": (0.5, 3.0),            # NE to W (Java Sea is N)
    "Surabaya": (0.5, 3.0),           # NE to W (Java Sea is N)
    "Semarang": (0.5, 3.0),           # NE to W (Java Sea is N)
    "Makassar": (1.5, 4.5),           # NW to S (Makassar Strait is W)
    "Denpasar": (0.5, 3.5),           # NE to W (Indian Ocean is S) - Bali
    "Medan": (0.5, 3.5),              # NE to W (Malacca Strait is E)
    "Palembang": (0.5, 3.5),          # NE to W (Java Sea is E)
    "Bandung": (0.0, 2*PI),           # Inland Java
    "Yogyakarta": (0.0, 2*PI),        # Inland Java

    # Southeast Asia - Philippines (archipelago)
    "Manila": (0.5, 3.0),             # NE to W (Manila Bay is W, South China Sea)
    "Cebu": (0.5, 3.5),               # Island city - needs careful handling
    "Davao": (1.5, 4.5),              # NW to S (Davao Gulf is S)
    "Quezon City": (0.5, 3.0),        # NE to W (part of Metro Manila)

    # Southeast Asia - Malaysia
    "Kuala Lumpur": (0.5, 3.5),       # NE to W (Strait of Malacca is W)
    "George Town": (0.5, 3.0),        # NE to W (Andaman Sea is W) - Penang
    "Johor Bahru": (0.5, 3.5),        # NE to W (Strait of Singapore is S)
    "Ipoh": (0.0, 2*PI),              # Inland
    "Kuching": (0.5, 3.0),            # NE to W (South China Sea is N)

    # Southeast Asia - Myanmar
    "Yangon": (0.5, 3.0),             # NE to W (Andaman Sea is S)
    "Mandalay": (0.0, 2*PI),          # Inland
    "Naypyidaw": (0.0, 2*PI),         # Inland

    # Southeast Asia - Singapore
    "Singapore": (0.5, 3.5),          # Island city - also in ISLAND_CITIES

    # Southeast Asia - Cambodia & Laos
    "Phnom Penh": (0.0, 2*PI),        # Inland
    "Siem Reap": (0.0, 2*PI),         # Inland
    "Vientiane": (0.0, 2*PI),         # Inland
    "Luang Prabang": (0.0, 2*PI),     # Inland

    # South Asia - India (CRITICAL - many coastal cities) - TIGHTENED
    "Mumbai": (0.0, 2.5),             # E to NW (Arabian Sea is W)
    "Chennai": (2.5, 3.8),            # Strictly W (Bay of Bengal is E) - tighter
    "Kolkata": (2.5, 3.8),            # Strictly W (Bay of Bengal is S) - tighter
    "Visakhapatnam": (2.5, 3.8),      # Strictly W (Bay of Bengal is E) - tighter
    "Kochi": (0.0, 2.5),              # E to NW (Arabian Sea is W)
    "Thiruvananthapuram": (0.0, 2.5), # E to NW (Arabian Sea is W)
    "Surat": (0.0, 2.5),              # E to NW (Arabian Sea is W)
    "Goa": (0.0, 2.5),                # E to NW (Arabian Sea is W)
    "Mangalore": (0.0, 2.5),          # E to NW (Arabian Sea is W)
    "Coimbatore": (0.0, 2*PI),        # Inland Tamil Nadu
    "Guwahati": (0.0, 2*PI),          # Inland Assam
    "Vadodara": (0.0, 2*PI),          # Inland Gujarat
    "Ahmedabad": (0.0, 2.5),          # E to NW (Gulf of Khambhat is W)

    # South Asia - Pakistan
    "Karachi": (0.0, 2.5),            # E to NW (Arabian Sea is S/W)

    # South Asia - Bangladesh
    "Dhaka": (0.5, 3.5),              # NE to W (Bay of Bengal is S)
    "Chittagong": (1.5, 4.5),         # NW to S (Bay of Bengal is S/W)
    "Khulna": (0.5, 3.5),             # NE to W (Bay of Bengal is S)

    # South Asia - Sri Lanka (island)
    "Colombo": (0.0, 2.5),            # E to NW (Indian Ocean is W)
    "Galle": (0.5, 3.0),              # NE to W (Indian Ocean is S/W)
    "Kandy": (0.0, 2*PI),             # Inland Sri Lanka

    # Middle East / Gulf
    "Dubai": (3.5, 4.7),              # SW to S only (Persian Gulf is N)
    "Abu Dhabi": (3.5, 4.7),          # SW to S only (Persian Gulf is N)
    "Sharjah": (3.5, 4.7),            # SW to S only (Persian Gulf is N)
    "Muscat": (0.0, 2.5),             # E to NW (Gulf of Oman is N)
    "Doha": (3.5, 5.5),               # SW to S (Persian Gulf surrounds)
    "Manama": (3.5, 5.5),             # SW to S (Persian Gulf surrounds)
    "Kuwait City": (3.5, 5.5),        # SW to S (Persian Gulf is E)
    "Dammam": (0.0, 2.5),             # E to NW (Persian Gulf is E)
    "Jeddah": (0.0, 2.5),             # E to NW (Red Sea is W)
    "Basra": (0.5, 3.5),              # NE to W (Persian Gulf is S)
    "Aden": (0.5, 3.0),               # NE to W (Gulf of Aden is S)

    # Middle East - Mediterranean
    "Tel Aviv": (0.0, 2.5),           # E to NW (Mediterranean is W)
    "Haifa": (0.0, 2.5),              # E to NW (Mediterranean is W)
    "Beirut": (0.0, 2.5),             # E to NW (Mediterranean is W)
    "Tripoli Lebanon": (0.0, 2.5),    # E to NW (Mediterranean is W)

    # Turkey
    "Istanbul": (0.5, 3.5),           # NE to W (Bosphorus/Sea of Marmara)
    "Izmir": (0.0, 2.5),              # E to NW (Aegean Sea is W)
    "Antalya": (0.5, 3.0),            # NE to W (Mediterranean is S)

    # === OCEANIA ===
    # Australia - East Coast (ocean is E) - STRICTLY WEST only (π±0.5 = 2.64 to 3.64)
    # These cities are very close to the Pacific, need strict westward placement
    "Sydney": (2.5, 3.7),             # Strictly W (Pacific is E) - tighter
    "Brisbane": (2.5, 3.7),           # Strictly W (Pacific is E) - tighter
    "Gold Coast": (2.5, 3.5),         # Strictly W (Pacific is E) - tighter, very coastal
    "Cairns": (2.5, 3.7),             # Strictly W (Coral Sea is E)
    "Newcastle": (2.5, 3.5),          # Strictly W (Pacific is E) - tighter
    "Wollongong": (2.5, 3.5),         # Strictly W (Pacific is E) - tighter, very coastal
    "Sunshine Coast": (2.5, 3.5),     # Strictly W (Pacific is E) - tighter
    "Townsville": (2.5, 3.7),         # Strictly W (Coral Sea is E)
    "Mackay": (2.5, 3.7),             # Strictly W (Coral Sea is E)
    "Rockhampton": (2.5, 3.5),        # Strictly W (Pacific is E) - tighter
    "Bundaberg": (2.5, 3.5),          # Strictly W (Pacific is E) - tighter

    # Australia - South Coast (ocean is S) - go N only (π/2 ±0.5 = 1.07 to 2.07)
    "Melbourne": (1.0, 2.2),          # N to NW (Bass Strait is S) - tighter
    "Adelaide": (1.0, 2.2),           # N to NW (Gulf St Vincent is S/W)
    "Geelong": (1.0, 2.2),            # N to NW (Port Phillip Bay is S)
    "Hobart": (1.0, 2.0),             # Strictly N (sea is S) - very tight, Tasmania is small
    "Launceston": (2.5, 3.7),         # W only (Bass Strait is N) - Tasmania

    # Australia - West Coast (ocean is W) - go E/NE/SE
    "Perth": (5.5, 7.5),              # NE to E (Indian Ocean is W)
    "Broome": (5.5, 7.5),             # NE to E (Indian Ocean is W)

    # Australia - North Coast (ocean is N) - go S/SE/SW
    "Darwin": (3.5, 5.5),             # SW to SE (Timor Sea is N)

    # Australia - Inland (no restrictions)
    "Canberra": (0.0, 2*PI),          # Inland
    "Alice Springs": (0.0, 2*PI),     # Inland
    "Toowoomba": (0.0, 2*PI),         # Inland
    "Ballarat": (0.0, 2*PI),          # Inland
    "Bendigo": (0.0, 2*PI),           # Inland
    "Kalgoorlie": (0.0, 2*PI),        # Inland

    # New Zealand - ocean surrounds, go inland where possible
    "Auckland": (3.5, 5.5),           # SW to S (Tasman Sea is W, Pacific is E) - narrow isthmus
    "Wellington": (0.5, 2.5),         # NE to NW (Cook Strait is S)
    "Christchurch": (1.5, 4.5),       # NW to S (Pacific is E)
    "Hamilton": (0.0, 2*PI),          # Inland enough
    "Tauranga": (1.5, 4.5),           # NW to S (Bay of Plenty is N/E)
    "Dunedin": (1.5, 4.5),            # NW to S (Pacific is E)
    "Napier": (1.5, 4.5),             # NW to S (Hawke Bay is E)
    "Palmerston North": (0.0, 2*PI),  # Inland
    "Nelson": (0.5, 3.5),             # NE to W (Tasman Bay is N)
    "Rotorua": (0.0, 2*PI),           # Inland
    "Queenstown": (0.0, 2*PI),        # Inland (lakes)
    "Invercargill": (0.5, 2.5),       # NE to NW (Foveaux Strait is S)

    # Papua New Guinea
    "Port Moresby": (0.5, 2.5),       # NE to NW (Coral Sea is S)
    "Lae": (0.5, 3.5),                # NE to W (Solomon Sea is E)
    "Mount Hagen": (0.0, 2*PI),       # Inland highlands

    # Pacific Islands - handled via ISLAND_CITIES for most
    "Honolulu": (0.0, 2*PI),          # Island - handled via ISLAND_CITIES
    "Hilo": (0.0, 2*PI),              # Island - handled via ISLAND_CITIES

    # === ISLAND CITIES (special - very limited offset) ===
    "Port Louis": (0.0, 2*PI),        # Mauritius island - handled via reduced offset
}

# Island cities that need very limited dispersion (< 0.1 degrees / ~10km)
ISLAND_CITIES = {
    # Pacific Islands
    "Port Louis",       # Mauritius - small island
    "Honolulu",         # Hawaii - island
    "Hilo",             # Hawaii - island
    "Suva",             # Fiji
    "Nadi",             # Fiji
    "Lautoka",          # Fiji
    "Port Vila",        # Vanuatu
    "Apia",             # Samoa
    "Nuku'alofa",       # Tonga
    "Papeete",          # Tahiti
    "Guam",             # Island
    "Noumea",           # New Caledonia

    # Southeast Asia Islands
    "Singapore",        # City-state island
    "Naha",             # Okinawa Japan
    "Macau",            # Small territory
    "Hong Kong",        # Dense coastal territory

    # Philippines - archipelago nation (all cities are on islands)
    "Manila",           # Luzon island
    "Cebu",             # Cebu island
    "Davao",            # Mindanao island
    "Quezon City",      # Luzon island (Metro Manila)

    # Indonesia - archipelago nation
    "Jakarta",          # Java island
    "Surabaya",         # Java island
    "Bandung",          # Java island
    "Semarang",         # Java island
    "Yogyakarta",       # Java island
    "Denpasar",         # Bali island
    "Makassar",         # Sulawesi island
    "Medan",            # Sumatra island
    "Palembang",        # Sumatra island

    # Taiwan - island nation
    "Taipei",           # Taiwan island
    "Kaohsiung",        # Taiwan island
    "Taichung",         # Taiwan island
    "Tainan",           # Taiwan island

    # Sri Lanka - island nation
    "Colombo",          # Sri Lanka
    "Kandy",            # Sri Lanka
    "Galle",            # Sri Lanka

    # Japan islands (smaller ones)
    "Naha",             # Okinawa

    # Malaysia islands
    "George Town",      # Penang island

    # Thailand islands
    "Phuket",           # Phuket island

    # African islands
    "Zanzibar",         # Tanzania island
    "Antananarivo",     # Madagascar
    "Toamasina",        # Madagascar
    "Antsirabe",        # Madagascar

    # Peninsula and coastal cities - very limited dispersion
    "Miami",            # Florida peninsula - avoid Keys/Atlantic
    "Cancun",           # Yucatan peninsula - avoid Caribbean/Gulf
    "Vancouver",        # Coastal BC - ocean is west
    "Seattle",          # Puget Sound - water on multiple sides
    "San Francisco",    # Bay Area - water on multiple sides
    "San Diego",        # Coastal - Pacific is west
    "Los Angeles",      # Coastal - Pacific is west
    "Halifax",          # Nova Scotia peninsula - Atlantic
    "St. John's",       # Newfoundland - Atlantic on all sides

    # New Zealand (narrow islands - ALL cities need limited dispersion)
    "Auckland",         # North Island - narrow isthmus
    "Wellington",       # North Island - narrow at this point
    "Christchurch",     # South Island - coastal
    "Hamilton",         # North Island - relatively inland but NZ is narrow
    "Tauranga",         # North Island - coastal Bay of Plenty
    "Dunedin",          # South Island - coastal
    "Napier",           # North Island - coastal Hawke's Bay
    "Palmerston North", # North Island - inland but NZ is narrow
    "Nelson",           # South Island - coastal
    "Rotorua",          # North Island - inland but NZ is narrow
    "Queenstown",       # South Island - inland but narrow island
    "Invercargill",     # South Island - very southern, coastal

    # Australian coastal cities very close to ocean
    "Gold Coast",       # Very close to Pacific
    "Wollongong",       # Very close to Pacific
    "Newcastle",        # Close to Pacific
    "Sunshine Coast",   # Close to Pacific
    "Bundaberg",        # Close to Pacific
    "Hobart",           # Tasmania - small island
    "Launceston",       # Tasmania - small island
    "Cairns",           # Close to Great Barrier Reef/Pacific
    "Townsville",       # Close to Pacific
    "Mackay",           # Close to Pacific
    "Rockhampton",      # Close to Pacific
    "Brisbane",         # Coastal city
    "Sydney",           # Coastal - Pacific is east
    "Melbourne",        # Coastal - Port Phillip Bay
    "Adelaide",         # Coastal - Gulf St Vincent
    "Darwin",           # Coastal - Timor Sea
    "Geelong",          # Coastal - Port Phillip Bay

    # Pacific Islands (Fiji, Vanuatu, Samoa, PNG - all need limited dispersion)
    "Lautoka",          # Fiji
    "Nadi",             # Fiji
    "Port Vila",        # Vanuatu
    "Noumea",           # New Caledonia
    "Port Moresby",     # Papua New Guinea - coastal
    "Lae",              # Papua New Guinea - coastal
    "Mount Hagen",      # Papua New Guinea - inland but mountainous
    "Papeete",          # Tahiti
    "Nuku'alofa",       # Tonga
    "Guam",             # US territory - island
}

# Coastal cities that need moderate dispersion (< 50km) to avoid ocean placement
# These are cities near water but on larger landmasses than islands
COASTAL_CITIES = {
    # === EUROPE ===
    # Mediterranean cities
    "Barcelona", "Valencia", "Marseille", "Rome", "Naples", "Athens", "Istanbul",
    "Lisbon", "Porto", "Seville", "Malaga", "Nice", "Genoa", "Venice", "Palermo",
    "Izmir", "Antalya", "Split", "Dubrovnik",
    # North/Baltic Sea cities
    "London", "Manchester", "Birmingham", "Edinburgh", "Glasgow",
    "Dublin", "Cork", "Galway", "Limerick",  # Ireland
    "Amsterdam", "Rotterdam", "Hamburg", "Copenhagen", "Stockholm", "Helsinki",
    "Oslo", "Gothenburg", "Bremen", "Antwerp", "Bruges",
    # Atlantic cities
    "Bordeaux", "Nantes", "Bilbao", "A Coruña", "Vigo",
    # Black Sea
    "Odessa", "Varna", "Constanta", "Batumi",

    # === AFRICA ===
    # Mediterranean coast
    "Alexandria", "Cairo", "Tunis", "Sousse", "Sfax", "Algiers", "Oran",
    "Casablanca", "Rabat", "Tangier", "Tripoli", "Benghazi",
    # West Africa Atlantic coast
    "Dakar", "Thiès", "Saint-Louis", "Conakry", "Freetown", "Monrovia",
    "Abidjan", "Accra", "Lomé", "Lagos", "Port Harcourt",
    # East Africa coast
    "Mombasa", "Dar es Salaam", "Zanzibar", "Maputo", "Beira",
    # Southern Africa coast
    "Cape Town", "Durban", "Port Elizabeth", "East London", "Luanda", "Lobito",

    # === ASIA ===
    # Middle East coast
    "Dubai", "Abu Dhabi", "Doha", "Kuwait City", "Manama", "Muscat",
    "Jeddah", "Tel Aviv", "Haifa", "Beirut", "Aden",
    # South Asia coast
    "Mumbai", "Chennai", "Kolkata", "Karachi", "Chittagong", "Colombo",
    "Kochi", "Visakhapatnam", "Goa",
    # Southeast Asia coast
    "Bangkok", "Ho Chi Minh City", "Hanoi", "Da Nang", "Hai Phong",
    "Kuala Lumpur", "George Town", "Yangon", "Phnom Penh",
    # East Asia coast
    "Tokyo", "Osaka", "Yokohama", "Nagoya", "Kobe", "Fukuoka", "Hiroshima",
    "Seoul", "Busan", "Incheon", "Shanghai", "Shenzhen", "Guangzhou",
    "Hong Kong", "Tianjin", "Qingdao", "Dalian", "Xiamen", "Fuzhou",

    # === SOUTH AMERICA ===
    # Atlantic coast
    "Rio de Janeiro", "São Paulo", "Salvador", "Fortaleza", "Recife",
    "Porto Alegre", "Buenos Aires", "Montevideo", "Caracas",
    # Pacific coast
    "Lima", "Santiago", "Valparaiso", "Guayaquil", "Cali",

    # === NORTH AMERICA ===
    # Already in ISLAND_CITIES: Vancouver, Seattle, San Francisco, Los Angeles, San Diego, Miami, Halifax, St. John's
    # Additional coastal
    "Boston", "New York", "Philadelphia", "Washington DC", "Baltimore",
    "Tampa", "Orlando", "Jacksonville", "New Orleans", "Houston",
    "San Diego", "Portland", "Tijuana", "Cancun",
    "Toronto",  # Lake Ontario
    "Chicago", "Detroit", "Milwaukee",  # Great Lakes

    # === OCEANIA ===
    # Already in ISLAND_CITIES for most
    # Additional
    "Gold Coast", "Sunshine Coast", "Wollongong", "Newcastle",
}
