"""
TimberSync Database Client
PostgreSQL client for ForestHQ database operations.
"""

import asyncio
import asyncpg
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)


class ForestHQClient:
    """Async PostgreSQL client for ForestHQ database."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        database: str = "tm_api_development",
        user: str = "postgres",
        password: str = ""
    ):
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self._pool: Optional[asyncpg.Pool] = None

    async def connect(self) -> None:
        """Create connection pool."""
        if self._pool is None:
            self._pool = await asyncpg.create_pool(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                min_size=2,
                max_size=10
            )
            logger.info(f"Connected to ForestHQ database: {self.database}")

    async def close(self) -> None:
        """Close connection pool."""
        if self._pool:
            await self._pool.close()
            self._pool = None
            logger.info("Disconnected from ForestHQ database")

    @asynccontextmanager
    async def acquire(self):
        """Acquire a connection from the pool."""
        if self._pool is None:
            await self.connect()
        async with self._pool.acquire() as conn:
            yield conn

    # === Species Operations ===

    async def get_species_by_short_name(self, short_name: str, org_id: int = 65) -> Optional[Dict]:
        """Look up species by short name."""
        async with self.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, name, short_name, latin_name, category
                FROM species
                WHERE short_name = $1 AND organisation_id = $2
                """,
                short_name.upper(), org_id
            )
            return dict(row) if row else None

    async def get_all_species(self, org_id: int = 65) -> List[Dict]:
        """Get all species for an organization."""
        async with self.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, name, short_name, latin_name, category
                FROM species
                WHERE organisation_id = $1
                ORDER BY short_name
                """,
                org_id
            )
            return [dict(row) for row in rows]

    async def insert_species(self, species_data: Dict) -> int:
        """Insert a new species record."""
        async with self.acquire() as conn:
            return await conn.fetchval(
                """
                INSERT INTO species (name, short_name, latin_name, category, organisation_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
                RETURNING id
                """,
                species_data['name'],
                species_data['short_name'],
                species_data.get('latin_name'),
                species_data.get('category'),
                species_data.get('organisation_id', 65)
            )

    # === Block (Stand) Operations ===

    async def insert_block(self, block_data: Dict) -> int:
        """Insert a new block (stand) record."""
        async with self.acquire() as conn:
            return await conn.fetchval(
                """
                INSERT INTO blocks (ref_name, name, layer_id, legacy_gid, parent_type, parent_id, area, the_geom, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, ST_GeomFromEWKB(decode($8, 'hex')), NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
                RETURNING id
                """,
                block_data['ref_name'],
                block_data['name'],
                block_data['layer_id'],
                block_data['legacy_gid'],
                block_data.get('parent_type', 'Compartment'),
                block_data['parent_id'],
                block_data['area'],
                block_data['the_geom']
            )

    async def get_blocks_by_layer(self, layer_id: int) -> List[Dict]:
        """Get all blocks for a layer."""
        async with self.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, ref_name, name, legacy_gid, area, parent_id
                FROM blocks
                WHERE layer_id = $1
                ORDER BY name
                """,
                layer_id
            )
            return [dict(row) for row in rows]

    async def get_block_by_legacy_id(self, legacy_gid: int, layer_id: int) -> Optional[Dict]:
        """Look up block by original FW_Timber STAND_ID."""
        async with self.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, ref_name, name, legacy_gid, area, parent_id
                FROM blocks
                WHERE legacy_gid = $1 AND layer_id = $2
                """,
                legacy_gid, layer_id
            )
            return dict(row) if row else None

    # === Compartment Operations ===

    async def insert_compartment(self, comp_data: Dict) -> int:
        """Insert a new compartment record."""
        async with self.acquire() as conn:
            if comp_data.get('the_geom'):
                return await conn.fetchval(
                    """
                    INSERT INTO compartments (name, layer_id, the_geom, area, created_at, updated_at)
                    VALUES ($1, $2, ST_GeomFromEWKB(decode($3, 'hex')), $4, NOW(), NOW())
                    ON CONFLICT (id) DO NOTHING
                    RETURNING id
                    """,
                    comp_data['name'],
                    comp_data['layer_id'],
                    comp_data['the_geom'],
                    comp_data.get('area')
                )
            else:
                return await conn.fetchval(
                    """
                    INSERT INTO compartments (name, layer_id, created_at, updated_at)
                    VALUES ($1, $2, NOW(), NOW())
                    ON CONFLICT (id) DO NOTHING
                    RETURNING id
                    """,
                    comp_data['name'],
                    comp_data['layer_id']
                )

    async def get_compartment_by_name(self, name: str, layer_id: int) -> Optional[Dict]:
        """Look up compartment by name."""
        async with self.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, name, layer_id, area
                FROM compartments
                WHERE name = $1 AND layer_id = $2
                """,
                name, layer_id
            )
            return dict(row) if row else None

    # === Layer Operations ===

    async def insert_layer(self, layer_data: Dict) -> int:
        """Insert a new layer (site/tract container)."""
        async with self.acquire() as conn:
            return await conn.fetchval(
                """
                INSERT INTO layers (name, type, organisation_id, created_at, updated_at)
                VALUES ($1, $2, $3, NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
                RETURNING id
                """,
                layer_data['name'],
                layer_data.get('type', 'Site'),
                layer_data.get('organisation_id', 65)
            )

    async def get_layer_by_name(self, name: str, org_id: int = 65) -> Optional[Dict]:
        """Look up layer by name."""
        async with self.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, name, type
                FROM layers
                WHERE name = $1 AND organisation_id = $2
                """,
                name, org_id
            )
            return dict(row) if row else None

    # === Tree Operations ===

    async def insert_tree(self, tree_data: Dict) -> int:
        """Insert a tree record."""
        async with self.acquire() as conn:
            location_sql = "ST_GeomFromEWKB(decode($12, 'hex'))" if tree_data.get('location') else "NULL"
            return await conn.fetchval(
                f"""
                INSERT INTO trees (
                    parent_layer_id, dbh, height, volume, species_id,
                    inventory_sample_id, grade, status, time, name, location,
                    created_at, updated_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, {location_sql}, NOW(), NOW())
                RETURNING id
                """,
                tree_data['parent_layer_id'],
                tree_data['dbh'],
                tree_data.get('height'),
                tree_data.get('volume'),
                tree_data['species_id'],
                tree_data['inventory_sample_id'],
                tree_data.get('grade'),
                tree_data.get('status'),
                tree_data.get('time'),
                tree_data.get('name'),
                tree_data.get('location')
            )

    async def insert_trees_batch(self, trees: List[Dict]) -> int:
        """Batch insert multiple trees."""
        if not trees:
            return 0

        async with self.acquire() as conn:
            # Use COPY for efficient bulk insert
            count = 0
            for tree in trees:
                try:
                    await self.insert_tree(tree)
                    count += 1
                except Exception as e:
                    logger.warning(f"Failed to insert tree: {e}")
            return count

    # === Strata Operations ===

    async def insert_stratum(self, stratum_data: Dict) -> int:
        """Insert a stratum record."""
        async with self.acquire() as conn:
            return await conn.fetchval(
                """
                INSERT INTO strata (name, block_id, productivity_scale_factor, the_geom, area, colour, created_at, updated_at)
                VALUES ($1, $2, $3, ST_GeomFromEWKB(decode($4, 'hex')), $5, $6, NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
                RETURNING id
                """,
                stratum_data['name'],
                stratum_data['block_id'],
                stratum_data.get('productivity_scale_factor', 1.0),
                stratum_data.get('the_geom'),
                stratum_data.get('area'),
                stratum_data.get('colour')
            )

    # === Inventory Sample Operations ===

    async def insert_inventory_sample(self, sample_data: Dict) -> int:
        """Insert an inventory sample (plot) record."""
        async with self.acquire() as conn:
            if sample_data.get('location'):
                return await conn.fetchval(
                    """
                    INSERT INTO inventory_samples (name, location, created_at, updated_at)
                    VALUES ($1, ST_GeomFromEWKB(decode($2, 'hex')), NOW(), NOW())
                    RETURNING id
                    """,
                    sample_data['name'],
                    sample_data['location']
                )
            else:
                return await conn.fetchval(
                    """
                    INSERT INTO inventory_samples (name, created_at, updated_at)
                    VALUES ($1, NOW(), NOW())
                    RETURNING id
                    """,
                    sample_data['name']
                )

    # === Utility Methods ===

    async def execute(self, query: str, *args) -> str:
        """Execute a raw SQL query."""
        async with self.acquire() as conn:
            return await conn.execute(query, *args)

    async def fetch(self, query: str, *args) -> List[Dict]:
        """Fetch rows from a query."""
        async with self.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]

    async def fetchval(self, query: str, *args) -> Any:
        """Fetch a single value."""
        async with self.acquire() as conn:
            return await conn.fetchval(query, *args)

    async def count_table(self, table: str, where: str = None) -> int:
        """Count records in a table."""
        query = f"SELECT COUNT(*) FROM {table}"
        if where:
            query += f" WHERE {where}"
        return await self.fetchval(query)


# Singleton instance
_client: Optional[ForestHQClient] = None


def get_foresthq_client() -> ForestHQClient:
    """Get or create the ForestHQ client singleton."""
    global _client
    if _client is None:
        _client = ForestHQClient()
    return _client


async def init_client(
    host: str = "localhost",
    port: int = 5432,
    database: str = "tm_api_development",
    user: str = "postgres",
    password: str = ""
) -> ForestHQClient:
    """Initialize the ForestHQ client with custom settings."""
    global _client
    _client = ForestHQClient(host, port, database, user, password)
    await _client.connect()
    return _client
