"""
TimberSync Agent
Pydantic AI agent for FW_Timber → ForestHQ data translation.
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from datetime import datetime
import logging

from pydantic_ai import Agent, RunContext
from pydantic_ai.models.anthropic import AnthropicModel

from models import (
    UnitConversion, PRODUCT_CODE_MAP,
    TransformResult, LoadResult, ETLJob
)
from db_client import ForestHQClient, get_foresthq_client
from extractors import ExcelExtractor, ShapefileExtractor, extract_all_from_folder

logger = logging.getLogger(__name__)


@dataclass
class TimberSyncDeps:
    """Dependencies for TimberSync agent."""
    db_client: Optional[ForestHQClient] = None
    organisation_id: int = 65  # F&W org ID
    current_job: Optional[ETLJob] = None

    # Species cache for lookups
    species_cache: Optional[Dict[str, int]] = None

    # Session state
    last_extraction: Optional[Dict[str, Any]] = None
    last_transform: Optional[TransformResult] = None


# System prompt for TimberSync
SYSTEM_PROMPT = """You are TimberSync, a specialized data translation agent for forestry inventory systems.

Your primary purpose is to translate data from FW_Timber (legacy F&W Forestry system) into ForestHQ format.

## Your Capabilities:

### Data Extraction
- Extract stand data from Excel files and Shapefiles
- Parse inventory records (PER_ACR2 format)
- Read tree measurements
- Process plot/sample point data
- Extract tract and compartment hierarchies

### Data Transformation
- Convert units: acres→sq meters, inches→meters, feet→meters
- Reproject coordinates from Goode Homolosine to WGS84
- Map species codes between systems
- Map product codes to ForestHQ grades
- Aggregate inventory data into strata format

### Data Loading
- Insert blocks (stands) with PostGIS geometry
- Create compartment records
- Load tree records with proper species mapping
- Create strata from inventory aggregations
- Validate loaded data against source counts

## Key Mappings:

### Unit Conversions
- Acres × 4046.86 = Square meters
- Inches × 0.0254 = Meters (for DBH)
- Feet × 0.3048 = Meters (for heights)
- US Tons × 0.907185 = Metric Tons

### Entity Mapping
- FW_Timber Stands → ForestHQ Blocks
- FW_Timber Compartments → ForestHQ Compartments
- FW_Timber Tracts → ForestHQ Layers
- FW_Timber Plots → ForestHQ Inventory Samples
- FW_Timber Trees → ForestHQ Trees
- FW_Timber Inventory (PER_ACR2) → ForestHQ Strata

### Product Code Mapping
- 1 = Pulpwood
- 2 = Small Sawtimber
- 3 = Large Sawtimber
- 4 = Premerchantable
- 8 = Topwood
- 9 = Cull

## Workflow Guidelines:

1. **Always validate before loading** - Check record counts, required fields
2. **Process in order** - Tracts → Compartments → Stands → Inventory → Trees
3. **Create mappings first** - Species mapping before trees, compartments before stands
4. **Report progress** - Show counts at each stage
5. **Handle errors gracefully** - Log failures, continue with valid records

## Example Queries:
- "Import stands from /path/to/Stand.shp"
- "Extract inventory from TM Inventory Example.xlsx"
- "Sync all data from the FW_Timber sample folder"
- "Map species codes to ForestHQ"
- "Load extracted stands into ForestHQ"
- "Validate the import - compare source and target counts"

Remember: You are a data translation specialist. Be precise about counts, mappings, and transformations.
"""


# Create the agent
timbersync_agent = Agent(
    AnthropicModel('claude-sonnet-4-20250514'),
    deps_type=TimberSyncDeps,
    system_prompt=SYSTEM_PROMPT,
    retries=2
)


# === ETL Tools ===

@timbersync_agent.tool
async def extract_from_excel(
    ctx: RunContext[TimberSyncDeps],
    file_path: str,
    data_type: str = "all"
) -> Dict[str, Any]:
    """
    Extract data from an FW_Timber Excel file.

    Args:
        file_path: Path to the Excel file
        data_type: What to extract - "stands", "inventory", "trees", "plots", or "all"

    Returns:
        Extraction results with record counts
    """
    extractor = ExcelExtractor(file_path)

    result = {
        'success': True,
        'file': file_path,
        'sheets': extractor.list_sheets(),
        'extracted': {}
    }

    try:
        if data_type in ["all", "stands"]:
            stands = extractor.extract_stands()
            result['extracted']['stands'] = len(stands)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['stands'] = [s.model_dump() for s in stands]

        if data_type in ["all", "inventory"]:
            inventory = extractor.extract_inventory()
            result['extracted']['inventory'] = len(inventory)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['inventory'] = [i.model_dump() for i in inventory]

        if data_type in ["all", "trees"]:
            trees = extractor.extract_trees()
            result['extracted']['trees'] = len(trees)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['trees'] = [t.model_dump() for t in trees]

        if data_type in ["all", "plots"]:
            plots = extractor.extract_plots()
            result['extracted']['plots'] = len(plots)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['plots'] = plots

    except Exception as e:
        result['success'] = False
        result['error'] = str(e)

    return result


@timbersync_agent.tool
async def extract_from_shapefile(
    ctx: RunContext[TimberSyncDeps],
    file_path: str,
    entity_type: str = "stands"
) -> Dict[str, Any]:
    """
    Extract data from an FW_Timber Shapefile.

    Args:
        file_path: Path to the .shp file
        entity_type: What type of data - "stands", "tracts", or "compartments"

    Returns:
        Extraction results with record counts and field names
    """
    extractor = ShapefileExtractor(file_path)

    result = {
        'success': True,
        'file': file_path,
        'fields': extractor.get_field_names(),
        'record_count': extractor.get_record_count(),
        'extracted': {}
    }

    try:
        if entity_type == "stands":
            stands = extractor.extract_stands()
            result['extracted']['stands'] = len(stands)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['stands'] = [s.model_dump() for s in stands]

        elif entity_type == "tracts":
            tracts = extractor.extract_tracts()
            result['extracted']['tracts'] = len(tracts)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['tracts'] = tracts

        elif entity_type == "compartments":
            comps = extractor.extract_compartments()
            result['extracted']['compartments'] = len(comps)
            if ctx.deps.last_extraction is None:
                ctx.deps.last_extraction = {}
            ctx.deps.last_extraction['compartments'] = comps

    except Exception as e:
        result['success'] = False
        result['error'] = str(e)

    return result


@timbersync_agent.tool
async def transform_stands_to_blocks(
    ctx: RunContext[TimberSyncDeps],
    layer_id: int,
    compartment_id: int
) -> TransformResult:
    """
    Transform extracted FW_Timber stands to ForestHQ blocks format.

    Args:
        layer_id: Target layer ID in ForestHQ
        compartment_id: Target compartment ID in ForestHQ

    Returns:
        Transformation results with converted data
    """
    if not ctx.deps.last_extraction or 'stands' not in ctx.deps.last_extraction:
        return TransformResult(
            success=False,
            source_count=0,
            transformed_count=0,
            errors=["No stands extracted. Run extract_from_excel or extract_from_shapefile first."]
        )

    stands = ctx.deps.last_extraction['stands']
    blocks = []
    errors = []

    for stand in stands:
        try:
            # Convert acres to square meters
            area_sqm = stand.get('gis_acres', 0) * UnitConversion.ACRES_TO_SQM

            block = {
                'ref_name': stand.get('map_label', ''),
                'name': stand.get('key_look', ''),
                'layer_id': layer_id,
                'legacy_gid': stand.get('stand_id', 0),
                'parent_type': 'Compartment',
                'parent_id': compartment_id,
                'area': area_sqm,
                'the_geom': stand.get('geometry_ewkb', '')
            }
            blocks.append(block)

        except Exception as e:
            errors.append(f"Failed to transform stand {stand.get('stand_id')}: {e}")

    result = TransformResult(
        success=len(errors) == 0,
        source_count=len(stands),
        transformed_count=len(blocks),
        skipped_count=len(stands) - len(blocks),
        errors=errors,
        data=blocks
    )

    ctx.deps.last_transform = result
    return result


@timbersync_agent.tool
async def transform_trees(
    ctx: RunContext[TimberSyncDeps],
    layer_id: int,
    sample_id: int
) -> TransformResult:
    """
    Transform extracted FW_Timber trees to ForestHQ format.

    Args:
        layer_id: Target layer ID
        sample_id: Inventory sample ID for these trees

    Returns:
        Transformation results
    """
    if not ctx.deps.last_extraction or 'trees' not in ctx.deps.last_extraction:
        return TransformResult(
            success=False,
            source_count=0,
            transformed_count=0,
            errors=["No trees extracted. Run extraction first."]
        )

    trees = ctx.deps.last_extraction['trees']
    hq_trees = []
    errors = []

    # Build species cache if needed
    if ctx.deps.species_cache is None and ctx.deps.db_client:
        species_list = await ctx.deps.db_client.get_all_species(ctx.deps.organisation_id)
        ctx.deps.species_cache = {s['short_name']: s['id'] for s in species_list}

    for tree in trees:
        try:
            # Convert units
            dbh_m = tree.get('dbh', 0) * UnitConversion.INCHES_TO_M
            height_m = None
            if tree.get('total_ht'):
                height_m = tree['total_ht'] * UnitConversion.FEET_TO_M

            # Map species
            species_code = tree.get('species_code', 'UKN')
            species_id = ctx.deps.species_cache.get(species_code.upper(), 388) if ctx.deps.species_cache else 388

            # Map product to grade
            grade = PRODUCT_CODE_MAP.get(tree.get('product_code'), '')

            hq_tree = {
                'parent_layer_id': layer_id,
                'dbh': dbh_m,
                'height': height_m,
                'species_id': species_id,
                'inventory_sample_id': sample_id,
                'grade': grade,
                'status': tree.get('grade_code', ''),
                'name': str(tree.get('serial_no', ''))
            }
            hq_trees.append(hq_tree)

        except Exception as e:
            errors.append(f"Failed to transform tree {tree.get('serial_no')}: {e}")

    return TransformResult(
        success=len(errors) == 0,
        source_count=len(trees),
        transformed_count=len(hq_trees),
        errors=errors,
        data=hq_trees
    )


@timbersync_agent.tool
async def load_blocks(ctx: RunContext[TimberSyncDeps]) -> LoadResult:
    """
    Load transformed blocks into ForestHQ database.

    Returns:
        Load results with insert counts
    """
    if not ctx.deps.last_transform or not ctx.deps.last_transform.data:
        return LoadResult(
            success=False,
            inserted_count=0,
            errors=["No transformed data available. Run transform_stands_to_blocks first."]
        )

    if not ctx.deps.db_client:
        return LoadResult(
            success=False,
            inserted_count=0,
            errors=["Database client not connected."]
        )

    blocks = ctx.deps.last_transform.data
    inserted = 0
    errors = []

    for block in blocks:
        try:
            block_id = await ctx.deps.db_client.insert_block(block)
            if block_id:
                inserted += 1
        except Exception as e:
            errors.append(f"Failed to insert block {block.get('name')}: {e}")

    return LoadResult(
        success=len(errors) == 0,
        inserted_count=inserted,
        failed_count=len(blocks) - inserted,
        errors=errors
    )


@timbersync_agent.tool
async def get_species_mapping(ctx: RunContext[TimberSyncDeps]) -> Dict[str, Any]:
    """
    Get the current species mapping from ForestHQ.

    Returns:
        Dictionary of species short_name → id
    """
    if not ctx.deps.db_client:
        return {'success': False, 'error': 'Database not connected'}

    try:
        species = await ctx.deps.db_client.get_all_species(ctx.deps.organisation_id)
        ctx.deps.species_cache = {s['short_name']: s['id'] for s in species}

        return {
            'success': True,
            'count': len(species),
            'sample': list(ctx.deps.species_cache.items())[:10],
            'message': f"Loaded {len(species)} species codes"
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


@timbersync_agent.tool
async def validate_import(
    ctx: RunContext[TimberSyncDeps],
    layer_id: int
) -> Dict[str, Any]:
    """
    Validate imported data by comparing source and target counts.

    Args:
        layer_id: The layer ID to check

    Returns:
        Validation results
    """
    if not ctx.deps.db_client:
        return {'success': False, 'error': 'Database not connected'}

    try:
        # Get target counts
        blocks_count = await ctx.deps.db_client.count_table(
            'blocks',
            f"layer_id = {layer_id}"
        )

        # Get source counts from last extraction
        source_stands = len(ctx.deps.last_extraction.get('stands', [])) if ctx.deps.last_extraction else 0

        return {
            'success': True,
            'source': {
                'stands': source_stands
            },
            'target': {
                'blocks': blocks_count
            },
            'match': source_stands == blocks_count,
            'message': f"Source: {source_stands} stands, Target: {blocks_count} blocks"
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


@timbersync_agent.tool
async def connect_database(
    ctx: RunContext[TimberSyncDeps],
    host: str = "localhost",
    database: str = "tm_api_development",
    user: str = "postgres",
    password: str = ""
) -> Dict[str, Any]:
    """
    Connect to the ForestHQ PostgreSQL database.

    Args:
        host: Database host
        database: Database name
        user: Database user
        password: Database password

    Returns:
        Connection status
    """
    try:
        from db_client import init_client
        ctx.deps.db_client = await init_client(host, 5432, database, user, password)

        # Test connection
        count = await ctx.deps.db_client.count_table('organisations')

        return {
            'success': True,
            'message': f'Connected to {database} on {host}',
            'organisations_count': count
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


# === Convenience Functions ===

async def run_sync(
    source_folder: str,
    db_host: str = "localhost",
    db_name: str = "tm_api_development",
    db_user: str = "postgres",
    db_password: str = ""
) -> Dict[str, Any]:
    """
    Run a full sync from FW_Timber folder to ForestHQ.

    This is the main entry point for automated syncs.
    """
    deps = TimberSyncDeps()

    # Connect to database
    from db_client import init_client
    deps.db_client = await init_client(db_host, 5432, db_name, db_user, db_password)

    # Run the agent with a sync prompt
    result = await timbersync_agent.run(
        f"Please sync all data from {source_folder} to ForestHQ. "
        "Extract stands, inventory, and trees. Transform and load into the database. "
        "Report the final counts.",
        deps=deps
    )

    return {'output': result.output}


async def interactive_chat(message: str, deps: Optional[TimberSyncDeps] = None) -> str:
    """
    Interactive chat interface for TimberSync.
    """
    if deps is None:
        deps = TimberSyncDeps()

    result = await timbersync_agent.run(message, deps=deps)
    return result.output
