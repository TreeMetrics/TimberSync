"""
TimberSync Data Extractors
Tools for extracting data from FW_Timber Excel files and Shapefiles.
"""

import pandas as pd
import shapefile
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import logging
from pyproj import Transformer, CRS

from models import FWStand, FWTree, FWInventory, FWSpecies, TransformResult

logger = logging.getLogger(__name__)


class ExcelExtractor:
    """Extract data from FW_Timber Excel files."""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self._excel_file = None

    def _load_excel(self) -> pd.ExcelFile:
        """Load Excel file if not already loaded."""
        if self._excel_file is None:
            self._excel_file = pd.ExcelFile(self.file_path)
        return self._excel_file

    def list_sheets(self) -> List[str]:
        """List all sheet names in the Excel file."""
        excel = self._load_excel()
        return excel.sheet_names

    def extract_stands(self, sheet_name: str = "Stand Volume -At Last Invent") -> List[FWStand]:
        """Extract stand data from Stand Summary sheet."""
        df = pd.read_excel(self.file_path, sheet_name=sheet_name)

        stands = []
        for _, row in df.iterrows():
            try:
                stand = FWStand(
                    stand_id=int(row.get('StandKey', row.get('Stand', 0))),
                    key_look=str(row.get('StandName', row.get('KeyLook', ''))),
                    map_label=str(row.get('MapLabel', '')),
                    gis_acres=float(row.get('StandAcres', row.get('GIS_ACRES', 0))),
                    book_acres=float(row.get('BookAcres', 0)) if pd.notna(row.get('BookAcres')) else None,
                    dom_species=str(row.get('DomSpecies', '')) if pd.notna(row.get('DomSpecies')) else None,
                    year_origin=int(row.get('Est_Year', row.get('YearOrigin', 0))) if pd.notna(row.get('Est_Year', row.get('YearOrigin'))) else None,
                    tract_no=str(row.get('TractNo', '')) if pd.notna(row.get('TractNo')) else None,
                    comp_no=str(row.get('CompNo', '')) if pd.notna(row.get('CompNo')) else None
                )
                stands.append(stand)
            except Exception as e:
                logger.warning(f"Failed to parse stand row: {e}")

        logger.info(f"Extracted {len(stands)} stands from {sheet_name}")
        return stands

    def extract_inventory(self, sheet_name: str = "PER_ACR2") -> List[FWInventory]:
        """Extract per-acre inventory data."""
        df = pd.read_excel(self.file_path, sheet_name=sheet_name)

        inventory = []
        for _, row in df.iterrows():
            try:
                inv = FWInventory(
                    stand_id=int(row.get('Stand', row.get('StandKey', 0))),
                    key_look=str(row.get('KeyLook', row.get('StandName', ''))),
                    species=str(row.get('Species', row.get('Cover', ''))),
                    product_code=int(row.get('Product', row.get('Prod_Code', 0))),
                    dbh_class=int(row.get('DBH', row.get('DBHClass', 0))),
                    tpa=float(row.get('TREES_AC', row.get('TPA', 0))),
                    ba_per_acre=float(row.get('BA_AC', row.get('BAperAc', 0))) if pd.notna(row.get('BA_AC', row.get('BAperAc'))) else None,
                    tons_us=float(row.get('TONS_0', row.get('Prod_Tons', 0))),
                    merch_ht=float(row.get('MERCH_HT', 0)) if pd.notna(row.get('MERCH_HT')) else None,
                    total_ht=float(row.get('TOTAL_HT', 0)) if pd.notna(row.get('TOTAL_HT')) else None
                )
                inventory.append(inv)
            except Exception as e:
                logger.warning(f"Failed to parse inventory row: {e}")

        logger.info(f"Extracted {len(inventory)} inventory records from {sheet_name}")
        return inventory

    def extract_trees(self, sheet_name: str = "Trees") -> List[FWTree]:
        """Extract individual tree measurements."""
        df = pd.read_excel(self.file_path, sheet_name=sheet_name)

        trees = []
        for _, row in df.iterrows():
            try:
                tree = FWTree(
                    plot_no=int(row.get('PlotNo', row.get('Plot', 0))),
                    serial_no=int(row.get('SerialNo', row.get('TreeNo', 0))),
                    dbh=float(row.get('DBH', 0)),
                    merch_ht=float(row.get('MerchHT', row.get('MERCH_HT', 0))) if pd.notna(row.get('MerchHT', row.get('MERCH_HT'))) else None,
                    total_ht=float(row.get('TotalHT', row.get('TOTAL_HT', 0))) if pd.notna(row.get('TotalHT', row.get('TOTAL_HT'))) else None,
                    species_code=str(row.get('CoverNo', row.get('Species', ''))),
                    product_code=int(row.get('ProductCode', row.get('Product', 0))) if pd.notna(row.get('ProductCode', row.get('Product'))) else None,
                    grade_code=str(row.get('GradeCode', row.get('Grade', ''))) if pd.notna(row.get('GradeCode', row.get('Grade'))) else None
                )
                trees.append(tree)
            except Exception as e:
                logger.warning(f"Failed to parse tree row: {e}")

        logger.info(f"Extracted {len(trees)} trees from {sheet_name}")
        return trees

    def extract_plots(self, sheet_name: str = "Plots") -> List[Dict]:
        """Extract plot/sample point data."""
        df = pd.read_excel(self.file_path, sheet_name=sheet_name)

        plots = []
        for _, row in df.iterrows():
            try:
                plot = {
                    'plot_no': int(row.get('PlotNo', row.get('Plot', 0))),
                    'serial_no': int(row.get('SerialNo', 0)) if pd.notna(row.get('SerialNo')) else None,
                    'plot_type': str(row.get('PlotType', 'F')),
                    'plot_size': float(row.get('PlotSize', 0)) if pd.notna(row.get('PlotSize')) else None,
                    'stand_key': int(row.get('StandKey', row.get('Stand', 0))) if pd.notna(row.get('StandKey', row.get('Stand'))) else None,
                    'latitude': float(row.get('Latitude', row.get('LAT', 0))) if pd.notna(row.get('Latitude', row.get('LAT'))) else None,
                    'longitude': float(row.get('Longitude', row.get('LON', 0))) if pd.notna(row.get('Longitude', row.get('LON'))) else None
                }
                plots.append(plot)
            except Exception as e:
                logger.warning(f"Failed to parse plot row: {e}")

        logger.info(f"Extracted {len(plots)} plots from {sheet_name}")
        return plots

    def extract_multirow_volume(self, sheet_name: str = "Merch Stand Volume") -> List[Dict]:
        """Extract multi-row format volume data (by species/product)."""
        df = pd.read_excel(self.file_path, sheet_name=sheet_name)

        volumes = []
        for _, row in df.iterrows():
            try:
                vol = {
                    'stand': int(row.get('Stand', 0)),
                    'species_name': str(row.get('Species_Name', row.get('Species', ''))),
                    'prod_code': int(row.get('Prod_Code', row.get('Product', 0))),
                    'prod_name': str(row.get('Prod_Name', '')),
                    'tpa': float(row.get('TPA', 0)),
                    'ba_per_acre': float(row.get('BAperAc', 0)) if pd.notna(row.get('BAperAc')) else None,
                    'prod_tons': float(row.get('Prod_Tons', 0)),
                    'total_prod_tons': float(row.get('Total_Prod_Tons', 0)) if pd.notna(row.get('Total_Prod_Tons')) else None
                }
                volumes.append(vol)
            except Exception as e:
                logger.warning(f"Failed to parse volume row: {e}")

        logger.info(f"Extracted {len(volumes)} volume records from {sheet_name}")
        return volumes


class ShapefileExtractor:
    """Extract data from FW_Timber Shapefiles with coordinate transformation."""

    # Common source CRS for FW_Timber data
    GOODE_HOMOLOSINE = "+proj=igh +lon_0=0 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
    WGS84 = "EPSG:4326"

    def __init__(self, file_path: str, source_crs: str = None):
        self.file_path = Path(file_path)
        self.source_crs = source_crs or self.GOODE_HOMOLOSINE
        self._transformer = None

    def _get_transformer(self) -> Transformer:
        """Get coordinate transformer."""
        if self._transformer is None:
            self._transformer = Transformer.from_crs(
                self.source_crs,
                self.WGS84,
                always_xy=True
            )
        return self._transformer

    def _transform_coords(self, coords: List) -> List:
        """Transform coordinates from source CRS to WGS84."""
        transformer = self._get_transformer()

        def transform_point(point):
            x, y = transformer.transform(point[0], point[1])
            return [x, y]

        def transform_ring(ring):
            return [transform_point(p) for p in ring]

        # Handle different geometry types
        if isinstance(coords[0], (int, float)):
            # Single point
            return transform_point(coords)
        elif isinstance(coords[0][0], (int, float)):
            # Single ring (polygon exterior)
            return [transform_ring(coords)]
        else:
            # Multiple rings
            return [transform_ring(ring) for ring in coords]

    def _coords_to_ewkb(self, coords: List, geom_type: str = "Polygon") -> str:
        """Convert coordinates to EWKB hex format for PostGIS."""
        # This is a simplified implementation
        # In production, use shapely for proper EWKB encoding
        try:
            from shapely.geometry import shape, mapping
            from shapely import wkb

            if geom_type == "Polygon":
                geom = {"type": "Polygon", "coordinates": coords}
            elif geom_type == "Point":
                geom = {"type": "Point", "coordinates": coords}
            elif geom_type == "MultiPolygon":
                geom = {"type": "MultiPolygon", "coordinates": coords}
            else:
                geom = {"type": geom_type, "coordinates": coords}

            shapely_geom = shape(geom)
            # Set SRID to 4326 (WGS84)
            ewkb = wkb.dumps(shapely_geom, hex=True, include_srid=True, srid=4326)
            return ewkb
        except ImportError:
            logger.warning("Shapely not available, returning WKT instead")
            return None

    def extract_stands(self) -> List[FWStand]:
        """Extract stand data from shapefile."""
        sf = shapefile.Reader(str(self.file_path))

        # Get field names
        fields = [f[0] for f in sf.fields[1:]]  # Skip DeletionFlag

        stands = []
        for sr in sf.shapeRecords():
            try:
                # Get attributes as dict
                attrs = dict(zip(fields, sr.record))

                # Get and transform geometry
                geom = sr.shape.__geo_interface__
                transformed_coords = self._transform_coords(geom['coordinates'])
                ewkb = self._coords_to_ewkb(transformed_coords, geom['type'])

                stand = FWStand(
                    stand_id=int(attrs.get('STAND_ID', attrs.get('StandID', 0))),
                    key_look=str(attrs.get('KEY_LOOK', attrs.get('KeyLook', ''))),
                    map_label=str(attrs.get('MAP_LABEL', attrs.get('MapLabel', ''))),
                    gis_acres=float(attrs.get('GIS_ACRES', attrs.get('Acres', 0))),
                    book_acres=float(attrs.get('BOOK_ACRES', 0)) if attrs.get('BOOK_ACRES') else None,
                    dom_species=str(attrs.get('DOMSPECIES', attrs.get('DomSpec', ''))) if attrs.get('DOMSPECIES', attrs.get('DomSpec')) else None,
                    year_origin=int(attrs.get('YEARORIGIN', attrs.get('YearOrig', 0))) if attrs.get('YEARORIGIN', attrs.get('YearOrig')) else None,
                    tract_no=str(attrs.get('TRACT_NO', attrs.get('TractNo', ''))) if attrs.get('TRACT_NO', attrs.get('TractNo')) else None,
                    comp_no=str(attrs.get('COMP_NO', attrs.get('CompNo', ''))) if attrs.get('COMP_NO', attrs.get('CompNo')) else None,
                    geometry_ewkb=ewkb
                )
                stands.append(stand)
            except Exception as e:
                logger.warning(f"Failed to parse stand shape record: {e}")

        logger.info(f"Extracted {len(stands)} stands from {self.file_path}")
        return stands

    def extract_tracts(self) -> List[Dict]:
        """Extract tract data from shapefile."""
        sf = shapefile.Reader(str(self.file_path))
        fields = [f[0] for f in sf.fields[1:]]

        tracts = []
        for sr in sf.shapeRecords():
            try:
                attrs = dict(zip(fields, sr.record))

                geom = sr.shape.__geo_interface__
                transformed_coords = self._transform_coords(geom['coordinates'])
                ewkb = self._coords_to_ewkb(transformed_coords, geom['type'])

                tract = {
                    'tract_id': int(attrs.get('TRACT_ID', attrs.get('TractID', 0))),
                    'tract_no': str(attrs.get('TRACT_NO', attrs.get('TractNo', ''))),
                    'tract_name': str(attrs.get('TRACNAME', attrs.get('TractName', ''))),
                    'state': str(attrs.get('STATE', '')),
                    'county': str(attrs.get('COUNTY', '')),
                    'latitude': float(attrs.get('LATITUDE', 0)) if attrs.get('LATITUDE') else None,
                    'longitude': float(attrs.get('LONGITUDE', 0)) if attrs.get('LONGITUDE') else None,
                    'geometry_ewkb': ewkb
                }
                tracts.append(tract)
            except Exception as e:
                logger.warning(f"Failed to parse tract shape record: {e}")

        logger.info(f"Extracted {len(tracts)} tracts from {self.file_path}")
        return tracts

    def extract_compartments(self) -> List[Dict]:
        """Extract compartment data from shapefile."""
        sf = shapefile.Reader(str(self.file_path))
        fields = [f[0] for f in sf.fields[1:]]

        compartments = []
        for sr in sf.shapeRecords():
            try:
                attrs = dict(zip(fields, sr.record))

                geom = sr.shape.__geo_interface__
                transformed_coords = self._transform_coords(geom['coordinates'])
                ewkb = self._coords_to_ewkb(transformed_coords, geom['type'])

                comp = {
                    'comp_id': int(attrs.get('COMP_ID', attrs.get('CompID', 0))),
                    'comp_no': str(attrs.get('COMP_NO', attrs.get('CompNo', ''))),
                    'tract_no': str(attrs.get('TRACT_NO', attrs.get('TractNo', ''))),
                    'geometry_ewkb': ewkb
                }
                compartments.append(comp)
            except Exception as e:
                logger.warning(f"Failed to parse compartment shape record: {e}")

        logger.info(f"Extracted {len(compartments)} compartments from {self.file_path}")
        return compartments

    def get_field_names(self) -> List[str]:
        """Get field names from shapefile."""
        sf = shapefile.Reader(str(self.file_path))
        return [f[0] for f in sf.fields[1:]]

    def get_record_count(self) -> int:
        """Get number of records in shapefile."""
        sf = shapefile.Reader(str(self.file_path))
        return len(sf)


def extract_all_from_folder(folder_path: str) -> Dict[str, Any]:
    """Extract all FW_Timber data from a folder containing Excel and shapefiles."""
    folder = Path(folder_path)
    result = {
        'stands': [],
        'inventory': [],
        'trees': [],
        'plots': [],
        'tracts': [],
        'compartments': [],
        'volumes': []
    }

    # Find Excel files
    for xlsx_file in folder.glob("**/*.xlsx"):
        logger.info(f"Processing Excel file: {xlsx_file}")
        extractor = ExcelExtractor(str(xlsx_file))

        sheets = extractor.list_sheets()

        # Extract based on available sheets
        if any('Stand' in s for s in sheets):
            for sheet in sheets:
                if 'Stand' in sheet and 'Volume' in sheet:
                    result['stands'].extend(extractor.extract_stands(sheet))

        if 'PER_ACR2' in sheets:
            result['inventory'].extend(extractor.extract_inventory('PER_ACR2'))

        if 'Trees' in sheets:
            result['trees'].extend(extractor.extract_trees('Trees'))

        if 'Plots' in sheets:
            result['plots'].extend(extractor.extract_plots('Plots'))

        if 'Merch Stand Volume' in sheets:
            result['volumes'].extend(extractor.extract_multirow_volume('Merch Stand Volume'))

    # Find Shapefiles
    for shp_file in folder.glob("**/*.shp"):
        logger.info(f"Processing Shapefile: {shp_file}")
        extractor = ShapefileExtractor(str(shp_file))

        name_lower = shp_file.stem.lower()
        if 'stand' in name_lower:
            result['stands'].extend(extractor.extract_stands())
        elif 'tract' in name_lower:
            result['tracts'].extend(extractor.extract_tracts())
        elif 'comp' in name_lower:
            result['compartments'].extend(extractor.extract_compartments())

    logger.info(f"Extraction complete: {len(result['stands'])} stands, "
                f"{len(result['inventory'])} inventory records, "
                f"{len(result['trees'])} trees, "
                f"{len(result['tracts'])} tracts, "
                f"{len(result['compartments'])} compartments")

    return result
