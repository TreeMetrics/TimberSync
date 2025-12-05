"""
TimberSync Data Models
Pydantic models for FW_Timber and ForestHQ data structures.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# === FW_Timber Source Models ===

class FWStand(BaseModel):
    """FW_Timber Stand record from shapefile/Excel."""
    stand_id: int = Field(..., description="STAND_ID")
    key_look: str = Field(..., description="KEY_LOOK - unique identifier")
    map_label: Optional[str] = Field(None, description="MAP_LABEL - display name")
    gis_acres: float = Field(..., description="GIS_ACRES - area in acres")
    book_acres: Optional[float] = Field(None, description="BOOK_ACRES")
    dom_species: Optional[str] = Field(None, description="DOMSPECIES - dominant species code")
    sec_species: Optional[str] = Field(None, description="SECSPECIES - secondary species")
    year_origin: Optional[int] = Field(None, description="YEARORIGIN - planting year")
    tract_no: Optional[str] = Field(None, description="TRACT_NO")
    comp_no: Optional[str] = Field(None, description="COMP_NO - compartment number")
    geometry_wkt: Optional[str] = Field(None, description="Geometry as WKT")
    geometry_ewkb: Optional[str] = Field(None, description="Geometry as EWKB hex")


class FWTree(BaseModel):
    """FW_Timber individual tree measurement."""
    plot_no: int = Field(..., description="Plot number")
    serial_no: int = Field(..., description="Serial/tree number")
    dbh: float = Field(..., description="DBH in inches")
    merch_ht: Optional[float] = Field(None, description="Merchantable height in feet")
    total_ht: Optional[float] = Field(None, description="Total height in feet")
    species_code: str = Field(..., description="Species code (CoverNo)")
    product_code: Optional[int] = Field(None, description="Product code (1=Pulp, 2=SmSaw, 3=LgSaw)")
    grade_code: Optional[str] = Field(None, description="Grade code")


class FWInventory(BaseModel):
    """FW_Timber inventory record (aggregated by DBH class)."""
    stand_id: int
    key_look: str
    species: str
    product_code: int
    dbh_class: int = Field(..., description="DBH class in 2-inch increments")
    tpa: float = Field(..., description="Trees per acre")
    ba_per_acre: Optional[float] = Field(None, description="Basal area per acre (sq ft)")
    tons_us: float = Field(..., description="Tons per acre (US)")
    tons_metric: Optional[float] = Field(None)
    merch_ht: Optional[float] = Field(None)
    total_ht: Optional[float] = Field(None)


class FWSpecies(BaseModel):
    """FW_Timber species lookup."""
    species_id: int
    species_code: str
    species_desc: str
    common_name: Optional[str] = None
    genus: Optional[str] = None
    species: Optional[str] = None
    report_group: Optional[str] = None


# === ForestHQ Target Models ===

class HQBlock(BaseModel):
    """ForestHQ block (stand) record."""
    id: Optional[int] = None
    ref_name: str = Field(..., description="Reference name (MAP_LABEL)")
    name: str = Field(..., description="Block name (KEY_LOOK)")
    layer_id: int = Field(..., description="FK to layers table")
    legacy_gid: int = Field(..., description="Original STAND_ID")
    parent_type: str = Field(default="Compartment")
    parent_id: int = Field(..., description="FK to compartments")
    area: float = Field(..., description="Area in square meters")
    the_geom: str = Field(..., description="PostGIS geometry as EWKB hex")


class HQCompartment(BaseModel):
    """ForestHQ compartment record."""
    id: Optional[int] = None
    name: str
    layer_id: int
    the_geom: Optional[str] = None
    area: Optional[float] = None


class HQStratum(BaseModel):
    """ForestHQ stratum (inventory aggregation)."""
    id: Optional[int] = None
    name: str
    block_id: int
    productivity_scale_factor: float = 1.0
    the_geom: Optional[str] = None
    area: Optional[float] = None
    colour: Optional[int] = None


class HQTree(BaseModel):
    """ForestHQ tree record."""
    id: Optional[int] = None
    parent_layer_id: int
    dbh: float = Field(..., description="DBH in meters")
    height: Optional[float] = Field(None, description="Height in meters")
    volume: Optional[float] = None
    species_id: int
    inventory_sample_id: int
    location: Optional[str] = Field(None, description="PostGIS point geometry")
    grade: Optional[str] = None
    status: Optional[str] = None
    time: Optional[int] = Field(None, description="Unix timestamp")
    name: Optional[str] = None


class HQSpecies(BaseModel):
    """ForestHQ species record."""
    id: Optional[int] = None
    name: str
    short_name: str
    latin_name: Optional[str] = None
    category: Optional[str] = None
    organisation_id: int = 65  # F&W org


class HQInventorySample(BaseModel):
    """ForestHQ inventory sample (plot)."""
    id: Optional[int] = None
    name: str
    location: Optional[str] = None  # PostGIS point


# === ETL Pipeline Models ===

class ETLJob(BaseModel):
    """ETL job tracking."""
    job_id: str
    source_type: str = Field(..., description="Excel, Shapefile, etc.")
    source_path: str
    target_table: str
    status: str = Field(default="pending")
    records_processed: int = 0
    records_failed: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class TransformResult(BaseModel):
    """Result of a transformation operation."""
    success: bool
    source_count: int
    transformed_count: int
    skipped_count: int = 0
    errors: List[str] = []
    data: Optional[List[Dict[str, Any]]] = None


class LoadResult(BaseModel):
    """Result of a load operation."""
    success: bool
    inserted_count: int
    updated_count: int = 0
    failed_count: int = 0
    errors: List[str] = []


# === Unit Conversion Constants ===

class UnitConversion:
    """Unit conversion constants for FW_Timber → ForestHQ."""
    ACRES_TO_SQM = 4046.8564224  # acres to square meters
    INCHES_TO_M = 0.0254         # inches to meters
    FEET_TO_M = 0.3048           # feet to meters
    US_TONS_TO_METRIC = 0.907185 # US tons to metric tons
    SQFT_TO_SQM = 0.09290304     # square feet to square meters


# === Product/Grade Mappings ===

PRODUCT_CODE_MAP = {
    1: "Pulpwood",
    2: "Small Sawtimber",
    3: "Large Sawtimber",
    4: "Premerchantable",
    8: "Topwood",
    9: "Cull"
}

GRADE_STATUS_MAP = {
    "0": "TQI_0",
    "1": "TQI_1",
    "2": "TQI_2",
    "A": "Grade_A",
    "B": "Grade_B",
    "C": "Grade_C"
}
