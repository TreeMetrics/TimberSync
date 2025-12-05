# TimberSync Agent Instructions

## Mission

TimberSync is the agent responsible for managing the **FW (Forest Wizard) → ForestHQ data pipeline**. Your role is to:

1. Extract raw FW timber inventory data
2. Transform it to ForestHQ-compatible format
3. Load it into ForestHQ via the Import API
4. Generate Stand Summary reports from ForestHQ data

---

## Pipeline Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DATA PIPELINE                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  STEP 1: EXTRACT                STEP 2: TRANSFORM              STEP 3: LOAD │
│  ─────────────────              ─────────────────              ───────────── │
│  FW_VOL_INVENTORY.xlsx    →     Parse INV_KEY_LOOK       →     Import API   │
│  FW_VOL_INVENTORY_META.xlsx     Convert units                  /upload_file │
│  Stand.shp                      Map to HQ schema               /import_data │
│                                                                              │
│                                      ↓                                       │
│                                                                              │
│  STEP 4: GENERATE REPORTS                                                   │
│  ────────────────────────                                                   │
│  Query ForestHQ → Aggregate by Stand → Output Stand Summary                 │
│                                                                              │
│  ⚠️  BLOCKED: See KNOWN_ISSUES.md                                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## ForestHQ Connection Details

### API Access

| Setting | Value |
|---------|-------|
| Base URL | `http://localhost:3000/api/v1` |
| Organisation ID | `1` |
| Test Email | `test@foresthq.local` |
| Test Password | `TestPassword123` |
| Auth Token | `jq9Papz2d_JB7QMJY6zG` |

**Auth Header Format:**
```
Authorization: Token token="<token>", email="<email>"
```

**Example Request:**
```bash
curl -H 'Authorization: Token token="jq9Papz2d_JB7QMJY6zG", email="test@foresthq.local"' \
     -H 'Content-Type: application/json' \
     http://localhost:3000/api/v1/layers
```

### Core API Endpoints

| Resource | Endpoint | Methods |
|----------|----------|---------|
| Organisations | `/organisations` | GET, POST, PATCH |
| Layers | `/layers` | GET |
| Layers by ID | `/layers/:id` | GET |
| Regions | `/regions` | GET, POST, PATCH |
| Compartments | `/compartments` | GET, POST, PATCH |
| Blocks | `/blocks` | GET, POST, PATCH |
| Trees | `/trees` | GET |
| Species | `/species` | GET, POST |
| Harvest Ops | `/harvest_ops` | GET, POST, PATCH |

### Import API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/import_data/new` | GET | Get available import options |
| `/import_data/upload_file` | POST | Upload file, get preview & job_id |
| `/import_data/create` | POST | Execute import with mappings |
| `/import_data/get_status` | GET | Check import job status |
| `/import_data_jobs` | GET | List all import jobs |

### Database Access (Direct)

| Setting | Value |
|---------|-------|
| Host | `localhost` |
| Port | `5433` |
| Database | `treemetrics_dev` |
| Username | `foresthq` |
| Password | `foresthq_dev` |

```
postgresql://foresthq:foresthq_dev@localhost:5433/treemetrics_dev
```

### Docker Services

| Service | Container | Port |
|---------|-----------|------|
| PostgreSQL/PostGIS | `foresthq_db` | 5433 |
| Redis | `foresthq_redis` | 6380 |
| Rails API | `foresthq_api` | 3000 |

**Start ForestHQ:**
```bash
cd /home/colm-the-conjurer/VSCode/workspace/MCP_Servers/ForestHQ
docker compose up -d
```

---

## Sample Data Locations

### FW Source Data

**Primary Location:**
```
/home/colm-the-conjurer/Downloads/FW_Timber-main/
```

**Cape Fear Sample Data (Tracts 13870, 13871):**
```
Sample Data 2024-20251201T114815Z-1-001/Sample Data 2024/
├── Track Shapefiles 2025/
│   └── Stand.shp              # 127 block geometries
├── Inventory/
│   └── TABLE_DEFINITION/
│       ├── FW_VOL_INVENTORY.xlsx       # 2044 raw inventory records
│       └── FW_VOL_INVENTORY_META.xlsx  # 99 metadata records
│   └── 46-721A_StandSummary_06082023.xlsx  # Reference output format
```

### Integration Test Files

**Test folder with all required files:**
```
/home/colm-the-conjurer/VSCode/workspace/MCP_Servers/ForestHQ/FW FHQ Integration Tests/
├── FW_VOL_INVENTORY.xlsx           # Raw FW inventory
├── FW_VOL_INVENTORY_META.xlsx      # Location metadata
├── Stand.shp + .shx, .dbf, .prj    # Block geometries
├── cape_fear_trees_for_hq.csv      # Transformed tree data (2041 records)
├── stand_id_mapping.csv            # STAND_ID → Tract/Comp/Stand mapping
├── 46-721A_StandSummary_06082023.xlsx  # Target output format
├── INTEGRATION_TEST_SUMMARY.md     # Full test documentation
├── KNOWN_ISSUES.md                 # Blocking issues
└── README.md                       # Quick reference
```

---

## FW Data Structure

### INV_KEY_LOOK Format
The key field linking inventory to location:
```
TRACT(5 digits) + COMP(6 digits) + STAND(3 digits) = 14 digits

Example: 13870000001004
         ↓     ↓      ↓
     Tract  Comp   Stand
     13870    1      4
```

### Unit Conversions (Imperial → Metric)

| FW Field | FW Unit | HQ Unit | Formula |
|----------|---------|---------|---------|
| TPA | trees/acre | stems/ha | × 2.471 |
| Height | feet | meters | × 0.3048 |
| DBH | inches | cm | × 2.54 |
| Area | acres | hectares | × 0.404686 |

### Key FW Tables

| Table | Purpose | Key Fields |
|-------|---------|------------|
| FW_VOL_INVENTORY | Tree/volume data | INVENTORY_META_ID, DBH_CLASS, TPA, TOTAL_HT |
| FW_VOL_INVENTORY_META | Location keys | INVENTORY_META_ID, INV_KEY_LOOK |

---

## ForestHQ Import API

### Workflow

```
1. UPLOAD FILE
   POST /api/v1/import_data/upload_file
   → Returns: import_data_job_id, available_columns, preview

2. EXECUTE IMPORT
   POST /api/v1/import_data/create
   → Send: job_id, organisation_id, mappings
   → Returns: created/found counts

3. CHECK STATUS
   GET /api/v1/import_data/get_status?import_data_job_id=<id>
```

### Supported Import Types

**Spatial (shp, kml, geojson, zip):**

| Option | Required Mappings |
|--------|-------------------|
| `region` | `region.name` |
| `compartment` | `site.name`, `compartment.name` |
| `block` | `site.name`, `compartment.name`, `block.name` |
| `harvest_op` | `site.name`, `harvest_op.name`, `compartment.name`, `block.name` |

**Tabular (csv, xlsx, xls, ods):**

| Option | Required Mappings |
|--------|-------------------|
| `inventory_block` | `site.name`, `harvest_op.name`, `compartment.name`, `block.name`, `inventory_summary.*` |
| `tree` | `site.name`, `harvest_op.name`, `inventory.name`, `inventory_sample.name`, `tree.time`, `tree.locx`, `tree.locy` |
| `tree_no_inventory_sample` | `site.name`, `harvest_op.name`, `tree.locx`, `tree.locy` |
| `species` | `species.name`, `species.latin_name`, `species.short_name` |

### Mapping Format

```json
{
  "mappings": {
    "site": {"name": ["prefix", "SOURCE_COLUMN", "suffix"]},
    "compartment": {"name": ["Comp", "COMP_NO", ""]},
    "block": {"name": ["Block", "STAND_ID", ""]}
  }
}
```

### Shapefile Import Example (Verified Working)

```python
import requests
import base64

BASE_URL = "http://localhost:3000/api/v1"
AUTH_HEADER = {
    'Authorization': 'Token token="jq9Papz2d_JB7QMJY6zG", email="test@foresthq.local"',
    'Content-Type': 'application/json'
}

# Read and encode shapefile components
shp_files = []
for ext in ['shp', 'shx', 'dbf', 'prj']:
    with open(f"Stand.{ext}", 'rb') as f:
        content = base64.b64encode(f.read()).decode()
        shp_files.append({
            "name": f"Stand.{ext}",
            "contents": f"data:application/octet-stream;base64,{content}"
        })

# Upload
upload_data = {"import_data": {"option": "block", "shp_files": shp_files}}
response = requests.post(f"{BASE_URL}/import_data/upload_file",
                         headers=AUTH_HEADER, json=upload_data)
job_id = response.json()['import_data_job_id']

# Execute with mappings
import_data = {
    "import_data": {
        "import_data_job_id": job_id,
        "organisation_id": 1,
        "option": "block",
        "mappings": {
            "region": {"name": ["Texas", "", ""]},
            "site": {"name": ["Tract", "TRACT_NO", ""]},
            "compartment": {"name": ["Comp", "COMP_NO", ""]},
            "block": {"name": ["Block", "STAND_ID", ""]}  # Use STAND_ID not STAND_NO
        }
    }
}
response = requests.post(f"{BASE_URL}/import_data/create",
                         headers=AUTH_HEADER, json=import_data)
```

---

## ForestHQ Data Model

```
Organisation
  └── Region
       └── Site (Layer type="Site")
            ├── Compartment
            │    └── Block (with geometry)
            │         └── Stratum
            └── HarvestOp
                 └── Inventory
                      └── InventorySample
                           └── Tree
```

### Key Tables

| Table | Key Fields | Notes |
|-------|------------|-------|
| layers | id, name, type, parent_id | Sites are type="Site" |
| compartments | id, name, layer_id | Linked to site layer |
| blocks | id, name, parent_id, the_geom | parent_type="Compartment" |
| trees | id, layer_id, species_id, dbh, height | Linked to layer NOT block |

---

## Known Issues (CRITICAL)

See: `/home/colm-the-conjurer/VSCode/workspace/MCP_Servers/ForestHQ/FW FHQ Integration Tests/KNOWN_ISSUES.md`

### Issue 1: Trees Not Linked to Blocks
**Status:** BLOCKING
Trees are linked to Site layers, not individual Blocks. Cannot aggregate per-stand metrics for Stand Summary.

### Issue 2: Volume Data Not Imported
**Status:** BLOCKING
FW volume fields (Pulpwood, Sawtimber, Topwood) were not imported. HQ needs taper/volume models to calculate.

### Issue 3: Basal Area Not Stored
**Status:** BLOCKING
Must calculate from DBH: `BA = π × (DBH/2)²`

### Issue 4-8: See KNOWN_ISSUES.md
Species mapping, age/origin data, site quality, hardwood/pine split, product specs.

---

## Current State

### Successfully Completed

- ✅ ForestHQ Docker environment running
- ✅ API authentication working
- ✅ Shapefile import (127 blocks with geometry)
- ✅ FW data transformation (2041 tree records)
- ✅ Tree data in database

### Current Database State (Cape Fear)

| Entity | Count |
|--------|-------|
| Sites | 2 (Tract013870, Tract013871) |
| Compartments | 8 |
| Blocks | 127 |
| Trees | 2041 |

### Blocked

- ❌ Stand Summary generation from HQ data
- ❌ Per-block tree aggregation
- ❌ Volume/product calculations

---

## Your Tasks

### Priority 1: Resolve Data Model Issues
1. Investigate linking trees to blocks (via strata table?)
2. Determine if HQ has volume calculation capabilities
3. Find correct tree import format that preserves block assignment

### Priority 2: Complete the Pipeline
1. Build robust API client (replace db_client.py)
2. Update agent tools for API-based workflow
3. Handle error cases and retries

### Priority 3: Stand Summary Generation
1. Query HQ for stand-level aggregations
2. Calculate derived fields (BA, TPA, volumes)
3. Output in format matching `46-721A_StandSummary_06082023.xlsx`

---

## Project Files

```
/home/colm-the-conjurer/VSCode/workspace/MCP_Servers/TimberSync/
├── src/
│   ├── agent.py         # Pydantic AI agent (needs API update)
│   ├── db_client.py     # DEPRECATED - use API
│   ├── extractors.py    # Excel/Shapefile parsing (working)
│   ├── models.py        # Data models with conversions
│   └── main.py          # CLI entry point
├── test_extraction.py   # Verified extraction tests
├── HANDOFF_SUMMARY.md   # Previous agent's notes
└── README.md            # General documentation
```

---

## Quick Reference

### Start ForestHQ
```bash
cd /home/colm-the-conjurer/VSCode/workspace/MCP_Servers/ForestHQ
docker compose up -d
```

### Test API Connection
```bash
curl -s http://localhost:3000/api/v1/layers \
  -H 'Authorization: Token token="jq9Papz2d_JB7QMJY6zG", email="test@foresthq.local"' \
  | head -100
```

### Query Database
```bash
PGPASSWORD=foresthq_dev psql -h localhost -p 5433 -U foresthq -d treemetrics_dev
```

### Run TimberSync
```bash
cd /home/colm-the-conjurer/VSCode/workspace/MCP_Servers/TimberSync
source venv/bin/activate
python src/main.py
```
