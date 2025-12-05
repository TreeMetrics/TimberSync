#!/usr/bin/env python3
"""
TimberSync - FW_Timber → ForestHQ Data Translation Agent

Usage:
    python main.py                    # Interactive mode
    python main.py --sync /path/to/data  # Automated sync
    python main.py --extract /path/to/file.xlsx  # Extract only
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def interactive_mode():
    """Run TimberSync in interactive chat mode."""
    from agent import interactive_chat, TimberSyncDeps

    print("\n" + "="*60)
    print("  TimberSync - FW_Timber → ForestHQ Data Translation")
    print("="*60)
    print("\nCommands:")
    print("  'connect' - Connect to ForestHQ database")
    print("  'extract <path>' - Extract data from file")
    print("  'sync <folder>' - Full sync from folder")
    print("  'quit' - Exit")
    print("\nOr ask any question about the ETL process.")
    print("-"*60 + "\n")

    deps = TimberSyncDeps()

    while True:
        try:
            user_input = input("You: ").strip()

            if not user_input:
                continue

            if user_input.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break

            # Process with agent
            response = await interactive_chat(user_input, deps)
            print(f"\nTimberSync: {response}\n")

        except KeyboardInterrupt:
            print("\n\nInterrupted. Goodbye!")
            break
        except Exception as e:
            logger.error(f"Error: {e}")
            print(f"\nError: {e}\n")


async def sync_mode(source_folder: str, db_config: dict):
    """Run automated sync from folder."""
    from agent import run_sync

    logger.info(f"Starting sync from {source_folder}")

    result = await run_sync(
        source_folder,
        db_host=db_config.get('host', 'localhost'),
        db_name=db_config.get('database', 'tm_api_development'),
        db_user=db_config.get('user', 'postgres'),
        db_password=db_config.get('password', '')
    )

    print("\n" + "="*60)
    print("Sync Complete")
    print("="*60)
    print(result['output'])


async def extract_mode(file_path: str):
    """Extract data from a single file."""
    from extractors import ExcelExtractor, ShapefileExtractor

    path = Path(file_path)

    if path.suffix.lower() in ['.xlsx', '.xls']:
        extractor = ExcelExtractor(str(path))
        print(f"\nExcel file: {path.name}")
        print(f"Sheets: {extractor.list_sheets()}")

        # Extract what we can
        for sheet in extractor.list_sheets():
            print(f"\n--- Sheet: {sheet} ---")
            try:
                if 'Stand' in sheet:
                    stands = extractor.extract_stands(sheet)
                    print(f"  Stands: {len(stands)}")
                elif 'PER_ACR2' in sheet:
                    inv = extractor.extract_inventory(sheet)
                    print(f"  Inventory records: {len(inv)}")
                elif 'Trees' in sheet:
                    trees = extractor.extract_trees(sheet)
                    print(f"  Trees: {len(trees)}")
                elif 'Plots' in sheet:
                    plots = extractor.extract_plots(sheet)
                    print(f"  Plots: {len(plots)}")
            except Exception as e:
                print(f"  Could not extract: {e}")

    elif path.suffix.lower() == '.shp':
        extractor = ShapefileExtractor(str(path))
        print(f"\nShapefile: {path.name}")
        print(f"Fields: {extractor.get_field_names()}")
        print(f"Records: {extractor.get_record_count()}")

        # Determine type from filename
        name_lower = path.stem.lower()
        if 'stand' in name_lower:
            stands = extractor.extract_stands()
            print(f"Extracted {len(stands)} stands")
        elif 'tract' in name_lower:
            tracts = extractor.extract_tracts()
            print(f"Extracted {len(tracts)} tracts")
        elif 'comp' in name_lower:
            comps = extractor.extract_compartments()
            print(f"Extracted {len(comps)} compartments")

    else:
        print(f"Unsupported file type: {path.suffix}")


def main():
    parser = argparse.ArgumentParser(
        description='TimberSync - FW_Timber to ForestHQ ETL Agent'
    )
    parser.add_argument(
        '--sync',
        metavar='FOLDER',
        help='Run automated sync from folder'
    )
    parser.add_argument(
        '--extract',
        metavar='FILE',
        help='Extract data from a single file'
    )
    parser.add_argument(
        '--db-host',
        default='localhost',
        help='ForestHQ database host'
    )
    parser.add_argument(
        '--db-name',
        default='tm_api_development',
        help='ForestHQ database name'
    )
    parser.add_argument(
        '--db-user',
        default='postgres',
        help='ForestHQ database user'
    )
    parser.add_argument(
        '--db-password',
        default='',
        help='ForestHQ database password'
    )

    args = parser.parse_args()

    if args.sync:
        db_config = {
            'host': args.db_host,
            'database': args.db_name,
            'user': args.db_user,
            'password': args.db_password
        }
        asyncio.run(sync_mode(args.sync, db_config))

    elif args.extract:
        asyncio.run(extract_mode(args.extract))

    else:
        # Interactive mode
        asyncio.run(interactive_mode())


if __name__ == '__main__':
    main()
