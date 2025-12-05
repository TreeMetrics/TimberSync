# TimberSync Project Summary

**Last Updated:** 2025-12-04

## Project Overview

**Goal:** Build an ETL pipeline to migrate forestry data from **FW_Timber** (legacy F&W Forestry system) into **ForestHQ** (PostgreSQL-based forestry management platform).

**Project Location:** `/home/colm-the-conjurer/VSCode/workspace/MCP_Servers/TimberSync`

**Sample Data Location:** `/home/colm-the-conjurer/Downloads/FW_Timber-main`

---

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  FW_Timber      │     │   TimberSync     │     │  ForestHQ API   │
│  Excel/Shp      │ ──► │  Transform to    │ ──► │  /import_data   │
│  (Imperial)     │     │  HQ format       │     │  endpoints      │
└─────────────────┘     └──────────────────┘     └─────────────────┘
```

**Key Point:** TimberSync should use the **ForestHQ Import API**, NOT direct SQL insertion.

---

## ForestHQ Connection Details

### Database (Docker)

| Setting  | Value              |
|----------|--------------------|
| Host     | localhost          |
| Port     | 5433               |
| Database | treemetrics_dev    |
| Username | foresthq           |
| Password | foresthq_dev       |

```bash
# Connection string
postgresql://foresthq:foresthq_dev@localhost:5433/treemetrics_dev

# Direct psql access
docker exec -it foresthq_db psql -U foresthq -d treemetrics_dev
```

### Import API Endpoints

| Endpoint                             | Purpose                                   |
|--------------------------------------|-------------------------------------------|
| GET /api/v1/import_data/new          | Get available import options & parameters |
| POST /api/v1/import_data/upload_file | Upload file + get field mappings          |
| POST /api/v1/import_data             | Execute the import with mappings          |
| GET /api/v1/import_data/get_status   | Check import job status                   |

### Supported Import Types

| Option               | Description                        | File Types             |
|----------------------|------------------------------------|------------------------|
| region               | Create regions with polygons       | shp, zip, kml, geojson |
| compartment          | Create compartments                | shp, zip, kml, geojson |
| block                | Create forest blocks               | shp, zip, kml, geojson |
| harvest_op           | Create harvest operations + blocks | shp, zip, kml, geojson |
| inventory_harvest_op | Inventory at operation level       | csv, xlsx, xls, ods    |
| inventory_block      | Inventory at block level           | csv, xlsx, xls, ods    |
| tree                 | Individual tree data               | csv, xlsx, xls, ods    |
| species              | Species definitions                | csv, xlsx, xls, ods    |
| log_product          | Log product specs                  | csv, xlsx, xls, ods    |
| growth_event         | Growth/thinning schedules          | csv, xlsx, xls, ods    |

### Import API Workflow

```
1. Upload file → POST /api/v1/import_data/upload_file
   - Returns extracted data preview (first 20 rows)
   - Returns required_params (fields that MUST be mapped)
   - Returns expected_params (all available fields)
   - Returns import_data_job_id

2. Create mappings → Map FW columns to ForestHQ fields
   Example: {"site": {"name": ["", "FW_SITE_NAME", ""]}}

3. Execute import → POST /api/v1/import_data
   - Pass import_data_job_id + mappings + organisation_id
   - Returns results with created/found objects

4. Check status → GET /api/v1/import_data/get_status
```

---

## What TimberSync Does

### Step 1: Extract
- Parse FW_Timber Excel files (StandSummary.xlsx, TM Inventory Example.xlsx)
- Parse Shapefiles (Stand.shp, Compartment.shp, Tract.shp)

### Step 2: Transform
- Convert units (Imperial → Metric)
- Format data to match ForestHQ expected import format

### Step 3: Load via API
- Upload transformed files to ForestHQ Import API
- Map FW columns to HQ fields
- Execute import
- Monitor status

**Note:** TimberSync does NOT need to:
- Manage FK dependencies (API handles this)
- Transform coordinates (API does SRID conversion)
- Handle duplicate detection (API uses find_or_create)
- Direct SQL access

---

## Unit Conversions (Verified Working)

| From | To | Formula |
|------|----|---------|
| Acres | Square meters | × 4046.8564224 |
| Acres | Hectares | × 0.404686 |
| Inches (DBH) | Meters | × 0.0254 |
| Inches (DBH) | Centimeters | × 2.54 |
| Feet (height) | Meters | × 0.3048 |
| US Tons | Metric Tons | × 0.907185 |

**Test Results:** All conversions verified on 10 examples each.

---

## Data Mapping: FW_Timber → ForestHQ

### Entity Mapping

| FW_Timber | ForestHQ | Import Type |
|-----------|----------|-------------|
| Tracts | layers/regions | region |
| Compartments | compartments | compartment |
| Stands | blocks | block |
| Plots | inventory_samples | inventory_block |
| Trees | trees | tree |
| PER_ACR2 (inventory) | strata | inventory_block |

### Species Codes (F&W org_id=65)

| FW Code | ForestHQ ID | Common Name |
|---------|-------------|-------------|
| LBPI | 1212 | Loblolly Pine |
| SLPI | 1192 | Slash Pine |
| LOPI | 1193 | Longleaf Pine |

### Product Code Mapping

| Code | Name |
|------|------|
| 1 | Pulpwood |
| 2 | Small Sawtimber |
| 3 | Large Sawtimber |
| 4 | Premerchantable |
| 8 | Topwood |
| 9 | Cull |

---

## Source Data Files

### Excel Files
- `xlsx/StandSummary.xlsx` - 324 stand records, 14 sheets
- `xlsx/TM Inventory Example.xlsx` - 1,499 trees, 2,999 inventory records

### Shapefiles
- `Track Shapefiles 2025/Stand.shp` - 127 stands (Web Mercator EPSG:3857)
- `Track Shapefiles 2025/Compartment.shp`
- `Track Shapefiles 2025/Tract.shp`
- `FHQ Import data/Stands/stands_import.shp` - Already in WGS84

### Pre-existing FHQ Import Format
`FHQ_sample_inventory_import_formats.xlsx` defines expected import columns:
- `fw_tree_inventory` sheet: DBH (cm), Height (m), Species, Plot coords
- `stand_summary_inventory` sheet: Tract, Compartment, Stand keylook, Stems/ha

---

## Project Structure

```
TimberSync/
├── src/
│   ├── __init__.py
│   ├── main.py          # CLI entry point
│   ├── agent.py         # Pydantic AI agent + tools (NEEDS UPDATE for API)
│   ├── models.py        # Data models (FWStand, HQBlock, etc.)
│   ├── db_client.py     # Direct SQL client (DEPRECATED - use API instead)
│   └── extractors.py    # Excel + Shapefile parsing (KEEP)
├── test_extraction.py   # Verified extraction + unit conversion test
├── requirements.txt
├── .env.example
├── README.md
└── HANDOFF_SUMMARY.md   # This file
```

---

## What Needs to Be Updated

### 1. Replace `db_client.py` with API client

```python
# New: api_client.py
class ForestHQAPIClient:
    def __init__(self, base_url, org_id):
        self.base_url = base_url
        self.org_id = org_id

    async def upload_file(self, file_path, import_type):
        # POST /api/v1/import_data/upload_file
        pass

    async def execute_import(self, job_id, mappings):
        # POST /api/v1/import_data
        pass

    async def check_status(self, job_id):
        # GET /api/v1/import_data/get_status
        pass
```

### 2. Update agent tools

Replace direct SQL tools with API-based tools:
- `load_blocks` → `import_blocks_via_api`
- `connect_database` → `connect_api`

### 3. Update .env.example

```bash
# ForestHQ API
FORESTHQ_API_URL=http://localhost:PORT/api/v1  # Need API port
FORESTHQ_ORG_ID=65

# ForestHQ Database (for direct queries if needed)
FORESTHQ_HOST=localhost
FORESTHQ_PORT=5433
FORESTHQ_DATABASE=treemetrics_dev
FORESTHQ_USER=foresthq
FORESTHQ_PASSWORD=foresthq_dev
```

---

## Three-Step Pipeline (Updated)

```
STEP 1: CONVERSION (TimberSync - BUILT)
├── FW_Timber data (Imperial, Web Mercator)
├── → Unit conversion (acres→ha, in→cm, ft→m)
└── → Output: Files in FHQ expected format

STEP 2: LOAD VIA IMPORT API (NEEDS WORK)
├── Upload transformed files to ForestHQ API
├── Map FW columns to HQ fields
├── Execute import with organisation_id
└── Monitor job status

STEP 3: GENERATE STAND SUMMARY (NOT STARTED)
├── Query ForestHQ tables (or use export API?)
├── Aggregate by stand/species
└── Output format matching original StandSummary.xlsx
```

---

## Open Questions

1. **ForestHQ API port** - What port is the web service running on? (5433 is just Postgres)

2. **API Authentication** - Does the Import API require auth tokens?

3. **Stand Summary export** - Does ForestHQ have a built-in report/export for Stand Summary, or do we need to build the query?

4. **Validation criteria** - What fields in the output Stand Summary must match the input to confirm success?

---

## How to Run TimberSync (Current State)

```bash
# Setup
cd /home/colm-the-conjurer/VSCode/workspace/MCP_Servers/TimberSync
source venv/bin/activate
cp .env.example .env  # Add credentials

# Test extraction (works)
python test_extraction.py

# Interactive mode (works for extraction, load needs API update)
cd src && python main.py
```

---

## Key Files for Reference

| File | Purpose |
|------|---------|
| `/home/colm-the-conjurer/Downloads/FW_Timber-main/ETL_MAPPING.md` | Detailed field-by-field mapping |
| `TimberSync/src/models.py` | Pydantic models with conversion constants |
| `TimberSync/src/extractors.py` | Excel + Shapefile parsing logic |
| `TimberSync/test_extraction.py` | Verified extraction + unit conversion test |
| `FW_Timber-main/Inventory/FHQ_sample_inventory_import_formats.xlsx` | Target import format spec |

---

## Next Steps for Continuing Agent

1. **Get ForestHQ API port** and test connectivity
2. **Build API client** to replace direct SQL approach
3. **Update agent tools** to use Import API workflow
4. **Test full import** - upload Stand.shp via API
5. **Build Step 3** - Query/export Stand Summary from ForestHQ
6. **Validate roundtrip** - Compare input vs output Stand Summary
