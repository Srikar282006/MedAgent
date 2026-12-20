# configuration of pipeline

from pydantic_settings import BaseSettings,SettingsConfigDict
from pydantic import Field
# Field : adds metadata to each setting


class Settings(BaseSettings):
    '''
    all configs defined in one place only
    They are case-insenstive
    '''
    model_config=SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra = "ignore"
    )

    openai_api_key:str=Field(
        ...,
        description="Open AI API KEY for LLM and embeddings"
    )

    openai_embedding_model:str=Field(
        default="text-embedding-3-large",
        description="Open AI model Used to generate the vector embeddings"
    )

    openai_chat_model:str=Field(
        default="gpt-4o",
        description="OPenAI model used for agent reasoning"
    )

    langsmith_api_key:str=Field(
        ...,
        description="Langsmith API key for agent tracing"
    )

    langsmith_project:str=Field(
        default="clinical_trail_intelligence",
        description="Lnagsmith project name"
    )

    langsmith_tracing_v2: bool=Field(
        default=True,
        description="Enable langsmith tracing for all the agent runs"
    )

    gcp_project_id:str=Field(
        ...,
        description="GCP Project ID"
    )

    gcp_region:str=Field(
        default="us-central1",
        description="GCP Region for all the cloud resources"
    )

    gcs_bucket_name:str=Field(
        ...,
        description="Google cloud storAGE bucket name"
    )


    db_host: str = Field(
        ...,
        description="Cloud SQL host IP (local) or socket path (Cloud Run)"
    )

    db_port: str = Field(
        default=5432,
        description="PostgreSQL port"
    )

    db_name: str = Field(
        default="clinical_trial_db",
        description="PostgreSQL database name"
    )

    db_user: str = Field(
        ...,
        description="PostgreSQL database user"
    )

    db_password: str = Field(
        ...,
        description="PostgreSQL database password"
    )

    clinical_trials_base_url: str = Field(
        default="https://clinicaltrials.gov/api/v2",
        description="ClinicalTrials.gov API V2 base url"
    )

    clinical_trials_page_size: int = Field(
        default=100,
        description="Number of studies to fetch per API page"
    )


    pubmed_base_url: str = Field(
        default="https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
        description="Pubmed eutils API base url"
    )

    api_host: str = Field(
        default="0.0.0.0",
        description="FAST API Host address"
    )

    api_port: int = Field(
        default=8000,
        description="FAST API port"
    )

    api_env: str = Field(
        default="development",
        description="Environment name : development or production"
    )

    @property
    def database_url(self)-> str:
        '''
        builds the full async postgreSQL connection string from parts 
        we use asyncpg as the async postgresql driver
        asyncpg requires the connection string to start with :

        postgresql+asyncpg://

        returns:
        str:full connection url ready for asyncpg.create_pool()
        example: postgresql+asyncpq://mosaic_user:password@25.556.22.430:5432/mosaic
        '''
        return (
            f'postgresql+asyncpg://',
            f"{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}"
            f"/{self.db_name}"
        )

    @property
    def is_production(self)-> bool:
        '''
        returns True if the app is running in production
        '''
        return self.api_env.lower()=="production"

#singleton instance
settings=Settings()



