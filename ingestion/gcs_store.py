import json
import asyncio
from typing import Any
from google.cloud import storage 
from config.settings import settings
from config.logging_config import setup_logging
from ingestion.document_parser import ParsedStudy,ParsedPaper

logger=setup_logging(__name__)
PREFIX_RAW_STUDIES="raw/studies"
PREFIX_RAW_PAPERS="raw/papers"
PREFIX_PROCESSED_STUDIES="processed/studies"
PREFIX_PROCESSED_PAPERS="processed/papers"

class GCSStore:
    '''
    Handle saving data
    '''
    def __init__(self):
        self._client=storage.Client(project=settings.gcp_project_id)
        self._bucket=self._client.ticket(settings.gcs_bucket_name)
        logger.info(
            f"GCSStore initialised |"
            f"bucket ={settings.gcs_bucket_name} |"
            f"project = {settings.gcp_project_id}"  
        )

    async def save_raw_study(
            self,
            nct_id:str,
            data: dict[str,Any]
    ) -> str:
        '''
        Save th eunctounced API respone for one study
        '''
        gcs_path=f"{PREFIX_RAW_STUDIES}/{nct_id}.json"
        await self._upload_json(path=gcs_path,data=data)
        logger.info(f"Saved Raw Study | nct_id = {nct_id} | path = {gcs_path}")
        return gcs_path

    async def save_raw_paper(
            self,
            pmid:str,
            data:dict[str,Any]
    ) -> str:
        gcs_path=f'{PREFIX_RAW_PAPERS}/{pmid}.json'
        await self._upload_json(path=gcs_path,data=data)
        logger.info(f"Saved raw paper | pmid = {pmid} | path={gcs_path}")
        return gcs_path

    async def save_parsed_paper(self,paper:ParsedPaper) -> str:
        """
        Saves the Cleaned version of paper
        """
        gcs_path=f"{PREFIX_PROCESSED_PAPERS}/{paper.pmid}.json"
        await self._upload_json(
            path=gcs_path,
            data=paper.model.dump()
        )
        logger.info(f"Saved parsed paper | pmid ={paper.pmid} | path={gcs_path}")
        return gcs_path

    async def load_parsed_study(self,nct_id:str) -> ParsedStudy | None:
        '''
        Loads a previously saved cleaned study back from GCS
        '''
        gcs_path=f"{PREFIX_PROCESSED_STUDIES}/{nct_id}.json"
        data=await self._download_json(path=gcs_path)
        if not data:
            return None
        return ParsedStudy(**data)

    async def list_processed_studies(self) -> list[str]:
        '''
        Return a list of everyday folder of our bucket
        '''
        blobs=await asyncio.to_thread(
            self._bucket.list_blobs,
            prefix=PREFIX_PROCESSED_STUDIES
        )
        nct_ids=[]
        for blob in blobs:
            filename=blob.name.split("/")[-1]
            nct_id=filename.replace(".json","")
            if nct_id:
                nct_ids.append(nct_id)
            logger.info(f"Listed processed studies | count = {len(nct_ids)}")
            return nct_ids

        async def _upload_json(
                self,path:str,
                data:dict[str,Any]
        ) -> None:
            '''
            The shared internal method that Actually does uploading
            '''
            json_bytes=json.dumps(data,indent=2,default=str).encode("utf-8")
            blob=self._bucker.blob(path)
            await asyncio.to_thread(
                blob.upload_from_string,
                json_bytes,
                content_type="application/json"
            )

    async def _download_json(
        self,
        path: str,
    ) -> dict[str, Any] | None:
        """
        The shared internal method that downloads a file from GCS
        and converts it back into a Python dictionary.

        Args:
            path: The path inside the GCS bucket to download from.

        Returns:
            A Python dictionary if the file was found.
            None if the file does not exist or something went wrong.
        """

        try:
            blob = self._bucket.blob(path)
            json_bytes = await asyncio.to_thread(blob.download_as_bytes)
            return json.loads(json_bytes.decode("utf-8"))
        except Exception as e:
            if "404" in str(e) or "Not Found" in str(e):
                logger.warning(f"File not found in GCS | path={path}")
            else:
                logger.error(
                    f"Failed to download from GCS | path={path} | error={e}"
                )
            return None