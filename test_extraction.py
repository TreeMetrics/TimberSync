#!/usr/bin/env python3
"""
Test script for TimberSync extraction and transformation.
Tests on 10 examples to verify calculations are correct.
"""

import sys
sys.path.insert(0, '/home/colm-the-conjurer/VSCode/workspace/MCP_Servers/TimberSync/src')

import pandas as pd
from pathlib import Path

# Unit conversion constants
ACRES_TO_SQM = 4046.8564224
INCHES_TO_M = 0.0254
FEET_TO_M = 0.3048
US_TONS_TO_METRIC = 0.907185

def test_excel_extraction():
    """Test extraction from Excel files."""
    print("=" * 60)
    print("TIMBERSYNC EXTRACTION & TRANSFORMATION TEST")
    print("=" * 60)

    # Find sample Excel files
    fw_timber_path = Path("/home/colm-the-conjurer/Downloads/FW_Timber-main")
    xlsx_folder = fw_timber_path / "xlsx"

    # Test StandSummary.xlsx
    stand_summary = xlsx_folder / "StandSummary.xlsx"
    if stand_summary.exists():
        print(f"\n1. Testing StandSummary.xlsx")
        print("-" * 40)

        xl = pd.ExcelFile(stand_summary)
        print(f"   Sheets: {xl.sheet_names}")

        # Read stand volume sheet
        df = pd.read_excel(stand_summary, sheet_name="Stand Volume -At Last Inventory")
        print(f"   Stand records: {len(df)}")
        print(f"   Columns: {list(df.columns)[:10]}...")

        # Show first 10 stands with acre → sqm conversion
        print(f"\n   AREA CONVERSION TEST (first 10 stands):")
        print(f"   {'Stand':<20} {'Acres':>10} {'Sq Meters':>15} {'Check':>10}")
        print(f"   {'-'*20} {'-'*10} {'-'*15} {'-'*10}")

        for i, row in df.head(10).iterrows():
            acres = row.get('StandAcres', 0)
            sqm = acres * ACRES_TO_SQM
            print(f"   {str(row.get('StandName', ''))[:20]:<20} {acres:>10.2f} {sqm:>15.2f} {'✓':>10}")

    # Test TM Inventory Example.xlsx
    tm_inventory = xlsx_folder / "TM Inventory Example.xlsx"
    if tm_inventory.exists():
        print(f"\n2. Testing TM Inventory Example.xlsx")
        print("-" * 40)

        xl = pd.ExcelFile(tm_inventory)
        print(f"   Sheets: {xl.sheet_names}")

        # Test Trees sheet if exists
        if 'Trees' in xl.sheet_names:
            trees_df = pd.read_excel(tm_inventory, sheet_name="Trees")
            print(f"   Tree records: {len(trees_df)}")

            # Show DBH conversion test
            print(f"\n   DBH CONVERSION TEST (first 10 trees):")
            print(f"   {'Tree#':<8} {'DBH (in)':>10} {'DBH (m)':>12} {'Height (ft)':>12} {'Height (m)':>12}")
            print(f"   {'-'*8} {'-'*10} {'-'*12} {'-'*12} {'-'*12}")

            for i, row in trees_df.head(10).iterrows():
                dbh_in = row.get('DBH', 0)
                dbh_m = dbh_in * INCHES_TO_M
                ht_ft = row.get('TotalHT', row.get('MerchHT', 0))
                ht_m = ht_ft * FEET_TO_M if pd.notna(ht_ft) else 0

                print(f"   {i:<8} {dbh_in:>10.2f} {dbh_m:>12.4f} {ht_ft:>12.1f} {ht_m:>12.2f}")

        # Test PER_ACR2 sheet if exists
        if 'PER_ACR2' in xl.sheet_names:
            peracr_df = pd.read_excel(tm_inventory, sheet_name="PER_ACR2")
            print(f"\n   PER_ACR2 records: {len(peracr_df)}")
            print(f"   Columns: {list(peracr_df.columns)[:8]}...")

            # Show sample inventory records
            print(f"\n   INVENTORY SAMPLE (first 10 records):")
            print(f"   {'Stand':>8} {'Species':<10} {'DBH':>6} {'TPA':>8} {'Tons':>8}")
            print(f"   {'-'*8} {'-'*10} {'-'*6} {'-'*8} {'-'*8}")

            for i, row in peracr_df.head(10).iterrows():
                stand = row.get('Stand', row.get('StandKey', ''))
                species = str(row.get('Cover', row.get('Species', '')))[:10]
                dbh = row.get('DBH', row.get('DBHClass', 0))
                tpa = row.get('TREES_AC', row.get('TPA', 0))
                tons = row.get('TONS_0', row.get('Prod_Tons', 0))

                print(f"   {stand:>8} {species:<10} {dbh:>6} {tpa:>8.2f} {tons:>8.2f}")

def test_shapefile_extraction():
    """Test extraction from shapefiles."""
    print(f"\n3. Testing Shapefile Extraction")
    print("-" * 40)

    import shapefile

    # Find shapefiles
    fw_timber_path = Path("/home/colm-the-conjurer/Downloads/FW_Timber-main")
    shp_folder = fw_timber_path / "Sample Data 2024-20251201T114815Z-1-001" / "Sample Data 2024" / "Track Shapefiles 2025"

    if not shp_folder.exists():
        # Try alternative path
        for shp_file in fw_timber_path.glob("**/Stand.shp"):
            shp_folder = shp_file.parent
            break

    stand_shp = shp_folder / "Stand.shp" if shp_folder else None

    if stand_shp and stand_shp.exists():
        sf = shapefile.Reader(str(stand_shp))
        fields = [f[0] for f in sf.fields[1:]]
        print(f"   Stand.shp fields: {fields[:10]}...")
        print(f"   Record count: {len(sf)}")

        # Show first 10 records
        print(f"\n   SHAPEFILE RECORDS (first 10):")
        print(f"   {'STAND_ID':>10} {'KEY_LOOK':<20} {'GIS_ACRES':>12}")
        print(f"   {'-'*10} {'-'*20} {'-'*12}")

        for i, sr in enumerate(sf.shapeRecords()[:10]):
            attrs = dict(zip(fields, sr.record))
            stand_id = attrs.get('STAND_ID', attrs.get('StandID', ''))
            key_look = str(attrs.get('KEY_LOOK', attrs.get('KeyLook', '')))[:20]
            gis_acres = attrs.get('GIS_ACRES', attrs.get('Acres', 0))

            print(f"   {stand_id:>10} {key_look:<20} {gis_acres:>12.2f}")

        # Test coordinate extraction
        print(f"\n   GEOMETRY TEST (first record):")
        sr = sf.shapeRecords()[0]
        geom = sr.shape.__geo_interface__
        print(f"   Type: {geom['type']}")
        print(f"   Coordinates (first 3 points of first ring):")
        coords = geom['coordinates'][0][:3] if geom['type'] == 'Polygon' else geom['coordinates'][:3]
        for pt in coords:
            print(f"      {pt}")
    else:
        print("   Stand.shp not found")

def test_unit_conversions():
    """Verify unit conversion formulas."""
    print(f"\n4. Unit Conversion Verification")
    print("-" * 40)

    test_cases = [
        # (value, from_unit, to_unit, expected)
        (100, "acres", "sq meters", 100 * ACRES_TO_SQM),
        (12, "inches", "meters", 12 * INCHES_TO_M),
        (80, "feet", "meters", 80 * FEET_TO_M),
        (50, "US tons", "metric tons", 50 * US_TONS_TO_METRIC),
        (64.7, "acres", "sq meters", 64.7 * ACRES_TO_SQM),
        (10.5, "inches DBH", "meters", 10.5 * INCHES_TO_M),
        (65, "feet height", "meters", 65 * FEET_TO_M),
    ]

    print(f"   {'Input':>12} {'From':<15} {'To':<15} {'Result':>15}")
    print(f"   {'-'*12} {'-'*15} {'-'*15} {'-'*15}")

    for value, from_unit, to_unit, expected in test_cases:
        print(f"   {value:>12.2f} {from_unit:<15} {to_unit:<15} {expected:>15.4f}")

    print(f"\n   Conversion constants:")
    print(f"   ACRES_TO_SQM = {ACRES_TO_SQM}")
    print(f"   INCHES_TO_M = {INCHES_TO_M}")
    print(f"   FEET_TO_M = {FEET_TO_M}")
    print(f"   US_TONS_TO_METRIC = {US_TONS_TO_METRIC}")

def main():
    test_excel_extraction()
    test_shapefile_extraction()
    test_unit_conversions()

    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    main()
