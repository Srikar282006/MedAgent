import json
import uuid
from datetime import datetime
from openai import AsyncOpenAI
import asyncpg
from config.settings import settings
from config.logging_config import setup_logging

logger=setup_logging(__name__)

class EpisodicStore:
    """
    Stores and reterives agent reasoning sessions are episodes.
    """

    def __init__(self):
        self._pool: asyncpg.Pool | None= None
        self._openai = AsyncOpenAI(api_key=settings.openai_api_key)
        self._embedding_model=settings.openai_embedding_model
        logger.info("Episodic Memory intailised")


    async def _ensure_pool(self) -> None:
        """
        It ensure the database is open or not
        """
        if self._pool  is not None:
            return
        self._pool = await asyncpg.create_pool(
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
            user=settings.db_user,
            password=settings.db_password,
            min_size=1,
            max_size=5,
            init=self._init_connection,
        )
        logger.info("Episodic Store pool created")



    @staticmethod
    async def _init_connection(conn:asyncpg.Connection) -> None:
        """
        Register the custom pgvector VECTOR CodeC on a connection
        """
        await conn.set_type_codec(
            "vector",
            encoder=lambda v: json.dumps(v),
            decoder=lambda v: json.loads(v),
            schema ="public",
        )

    async def _embed(self,text:str) -> list[float]:
        response=await self._openai.embeddings.create(
            model=self._embedding_model,
            input=text,
            )
        return response.data[0].embedding

    async def save_episode(self,agent_name:str,content:str,nct_id: str| None=None,outcome:str | None=None)-> str:
        """
        Saves one agent reasoning session as an episode in Cloud SQL.
        """
        await self._ensure_pool()
        episode_id=str(uuid.uuid4())
        embedding=await self._embed(content)

        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO episodes
                (
                episode_id,
                agent_name,
                nct_id,
                content,
                outcome,
                embedding,
                created_at
                )
                VALUES($1,$2,$3,$4,$5,$6,$7)

""",
episode_id,agent_name,nct_id,content,outcome,embedding,datetime.utcnow()
            )
            logger.info(
            f"Episode saved | "
            f"agent={agent_name} | "
            f"nct_id={nct_id} | "
            f"outcome={outcome} | "
            f"episode_id={episode_id}"
        )
        return episode_id


    async def search_episodes(
            self,query:str,agent_name:str | None=None,top_k:int=5,
            min_similarity:float=0.5
    ) -> list[dict]:
        """
        Searches past episodes by semantic similarity to a query.
        """
        await self._ensure_pool
        query_embedding=await self._embed(query)
        sql="""
        SELECT
                episode_id,
                agent_name,
                nct_id,
                content,
                outcome,
                created_at,
                1 - (embedding <=> $1) AS similarity
                -- 1 - (embedding <=> $1) EXPLAINED:
                --
                -- embedding <=> $1
                -- The <=> operator is pgvector's cosine DISTANCE.
                -- It compares the embedding column (stored in the DB)
                -- against $1 (our query embedding).
                -- Result: a number from 0.0 to 2.0
                --   0.0 = identical (same meaning, same direction)
                --   2.0 = opposite (completely different meaning)
                --
                -- 1 - (cosine distance) converts to cosine SIMILARITY.
                -- This flips the scale so HIGHER = MORE SIMILAR:
                --   distance 0.0 → similarity 1.0 (identical)
                --   distance 0.5 → similarity 0.5
                --   distance 1.0 → similarity 0.0 (unrelated)
                --
                -- Similarity is more intuitive than distance —
                -- "similarity of 0.85" means clearly relevant.
                -- "distance of 0.15" means the same thing but
                -- is less obvious to humans reading the output.
                -- We use similarity for display, distance for sorting.
            FROM episodes
            WHERE 1 - (embedding <=> $1) >= $2
            -- WHERE filters out episodes below our threshold.
            -- Only episodes with similarity >= min_similarity pass.
            -- $1 = query_embedding, $2 = min_similarity
            --
            -- "WHERE 1=1" at the end of the FROM would also work
            -- as a base, but here we always have the similarity
            -- filter so we use it directly in WHERE.

        """
        params:list=[query_embedding,min_similarity]
        param_idx=3
        if agent_name:
            sql+=f"AND agent_name=${param_idx}"
            params.append(agent_name)
            param_idx+=1
        sql+=f"""
            ORDER BY embedding <==> $1
            --Sort results by cosine DISTANCE ascending.
            -- Ascending means SMALLEST distance first.
            -- Smallest distance = MOST SIMILAR = most relevant.
            -- We use the raw distance for sorting (not similarity)
            -- because it is more numerically precise for ordering.
            -- The similarity score we calculated above is for display.
            LIMIT ${param_idx}
            -- Return only the top_k most similar results.
            -- $param_idx will be the last parameter in our list.
"""
        params.append(top_k)

        async with self._pool.acquire() as conn:
            rows=await conn.fetch(sql,*params)
        episodes=[
            {
                "episode_id": row["episode_id"],
                "agent_name": row["agent_name"],
                "nct_id":     row["nct_id"],
                "content":    row["content"],
                "outcome":    row["outcome"],
                "similarity": round(float(row["similarity"]), 3),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]
        logger.info(
            f"Episode search complete | "
            f"query='{query[:50]}...' | "
            f"agent_filter={agent_name} | "
            f"results_found={len(episodes)}"
        )

        return episodes

    async def get_recent_episodes(
        self,
        agent_name: str | None = None,
        limit: int = 10,
    )-> list[dict]:
        """
        Returns the most recent episodes, newest first.
        """
        await self._ensure_pool()

        if agent_name:
            sql = """
                SELECT episode_id, agent_name, nct_id,
                       content, outcome, created_at
                FROM episodes
                WHERE agent_name = $1
                ORDER BY created_at DESC
                LIMIT $2
            """
            params = [agent_name, limit]
        else:
            sql = """
                SELECT episode_id, agent_name, nct_id,
                       content, outcome, created_at
                FROM episodes
                ORDER BY created_at DESC
                LIMIT $1
            """
            params = [limit]

        async with self._pool.acquire() as conn:
            rows = await conn.fetch(sql, *params)

        return [
            {
                "episode_id": row["episode_id"],
                "agent_name": row["agent_name"],
                "nct_id":     row["nct_id"],
                "content":    row["content"],
                "outcome":    row["outcome"],
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]
    
    async def count_episodes(
        self,
        agent_name: str | None = None,
    ) -> int:
        # -> int means this method returns a whole number (integer).
        """
        Returns the total number of episodes stored.
        """

        await self._ensure_pool()

        async with self._pool.acquire() as conn:

            if agent_name:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM episodes WHERE agent_name = $1",
                    agent_name,
                )
            else:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM episodes"
                )

        return count or 0

    async def close(self) -> None:
        """
        Closes the connection pool and releases all connections.

        In FastAPI, this is called in the lifespan shutdown handler.
        """

        if self._pool:
            await self._pool.close()
            self._pool = None
            logger.info("EpisodicStore pool closed")
        
         