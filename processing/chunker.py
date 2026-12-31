from dataclasses import dataclass
from typing import Any
from ingestion.document_parser import ParsedPaper,ParsedStudy
from config.logging_config import setup_logging
logger=setup_logging(__name__)

CHUNK_SIZE=500
OVERLAP_SIZE=50

@dataclass
class TextChunk:
    """
        One chunk of text from a study or paper, ready to be embedded.

    Think of this as a labelled envelope containing a piece of text.
    The label tells us everything about where this text came from
    and where it sits in the original document.

    Fields:
        chunk_id:    Unique identifier for this specific chunk.
                     Format: NCT_ID_chunk_0, NCT_ID_chunk_1, etc.
        nct_id:      Which study this chunk belongs to.
        chunk_text:  The actual text content of this chunk.
        chunk_index: Position of this chunk in the document.
                     0 = first chunk, 1 = second chunk, etc.
        source:      Where this chunk came from.
                     "study"  = from a ClinicalTrials.gov record
                     "paper"  = from a PubMed research paper
        word_count:  How many words are in this chunk.
                     Useful for debugging and quality checks.
    """
    chunk_id:str
    nct_id:str
    chunk_text:str
    source:str
    word_count:int


class Chunker:
    '''
    Splits study and paper documents into overlapping text chunks.
    '''

    def chunk_study(self,parsed_study: ParsedStudy) -> list[TextChunk]:
        """
        Takes on ParsedStudy and products a List of TextChunks
        """
        full_text=self._build_full_study_text(parsed_study)
        chunks=self._split_into_chunks(text=full_text,
                                       nct_id=parsed_study.pmid,source="study")
        chunks=self._split_into_chunks(text=full_text,
                                       nct_id=parsed_study.nct_id,source="study")
        logger.info(f"Chunked study {parsed_study.nct_id} into {len(chunks)} chunks.")
        return chunks

    # chunk may research studies at once
    def chunk_studies(self,studies: list[ParsedStudy]) -> list[TextChunk]:
        all_chunks: list[TextChunk] =[]
        for study in studies:
            chunks=self.chunk_study(study)
            all_chunks.extend(chunks)
        logger.info(f"Chunked {len(studies)} studies into {len(all_chunks)} total chunks.")
        return all_chunks

    def chunk_papers(self,papers:list[ParsedPaper]) -> list[TextChunk]:
        """
        Chunks a whole list of papers in one cell
        """
        all_chunks: list[TextChunk] =[]
        for paper in papers:
            chunks=self.chunk_papers(paper)
            all_chunks.extend(chunks)
        logger.info(
            f"Chunked all papers | "
            f" papers = {len(papers)}"
            f" total_chunks={len(all_chunks)}"
        )
        return all_chunks

    def _build_study_text(self,study:ParsedStudy) -> str:
        """Combines all a study's fields into one labelled text block.

        WHY LABEL EACH FIELD?
        When OpenAI embeds this text, the labels help the model
        understand what it is reading. "SPONSOR: Novo Nordisk"
        is much more informative than just "Novo Nordisk" sitting
        there with no context. Labels make embeddings more precise.

        WHY NOT JUST EMBED THE RAW JSON?
        Raw JSON has lots of noise — curly braces, quotes, nested
        keys that mean nothing to a language model. Plain labelled
        text is cleaner and produces better embeddings.

        Args:
            study: The ParsedStudy to convert to text.

        Returns:
            One long string containing all the study's key fields,
            each clearly labelled on its own line.
            """
        sections=[]
        sections.append(f"NCT_ID : {study.nct_id}")
        sections.append(f"TITLE : {study.title}")
        sections.append(f"SPONSOR : {study.sponsor}")
        sections.append(f"PHASE : {study.phase}")
        sections.append(f"STATUS : {study.status}")

        if study.conditions:
            sections.append(f"CONDITIONS: {', '.join(study.conditions)}")
        if study.interventions:
            sections.append(f"CONDITIONS: {', '.join(study.interventions)}")
        if study.primary_outcomes:
            sections.append(f"PRIMARY OUTCOMES {', '.join(study.primary_outcomes)}")
        if study.secondary_outcomes:
            sections.append(f"CONDITIONS: {', '.join(study.secondary_outcomes)}")
        if study.start_date:
            sections.append(f"START DATE : {study.start_date}")
        if study.completion_date:
            sections.append(f"COMPLETION DATE : {study.completion_date}")
        sections.append(f"RESULTS POSTED : {"YES" if study.results_posted else 'NO'}")

        if study.enrollment:
            sections.append(f"ENROLLMENT : {study.enrollment} participants")
        if study.protocol_amendments:
            sections.append(f"PROTOCOL AMENDMENTS: {', '.join(study.protocol_amendments)} filed")
        return "\n".join(sections)

    def _build_paper_text(self,paper:ParsedPaper) -> str:
        """
        Combines all a paper's fields into one labelled text block.
        Same idea as _build_study_text but for PubMed papers.

        Args:
            paper: The ParsedPaper to convert to text.

        Returns:
            One long string with all the paper's key fields labelled.
        """
        sections = []

        sections.append(f"PMID: {paper.pmid}")
        sections.append(f"TITLE: {paper.title}")

        if paper.journal:
            sections.append(f"JOURNAL: {paper.journal}")

        if paper.pub_date:
            sections.append(f"PUBLICATION DATE: {paper.pub_date}")

        if paper.authors:
            sections.append(
                f"AUTHORS: {', '.join(paper.authors[:5])}"
            )

        if paper.nct_ids_referenced:
            sections.append(
                f"CLINICAL TRIALS REFERENCED: "
                f"{', '.join(paper.nct_ids_referenced)}"
            )
        if paper.abstract:
            sections.append(f"ABSTRACT: {paper.abstract}")

        return "\n".join(sections)


    def _split_into_chunks(self,text:str,nct_id:str,source:str) -> list[TextChunk]:
        """
        The core splitting algorithm. Splits one long text into
        overlapping chunks of CHUNK_SIZE words each.

        HOW IT WORKS:
        1. Split the full text into individual words
        2. Use a sliding window of CHUNK_SIZE words
        3. Slide forward by (CHUNK_SIZE - OVERLAP_SIZE) words each time
        4. This creates the overlap — each chunk shares OVERLAP_SIZE
           words with the next one

        Args:
            text:   The full text to split.
            nct_id: Source document ID for naming chunks.
            source: "study" or "paper" for tagging chunks.

        Returns:
            List of TextChunk objects.
        """
        words=text.split()
        if not words:
            logger.warning(f"Empt text for nct_id={nct_id},source={source}.no chunks produced")
            return []
        chunks=list[TextChunk] =[]
        chunk_index=0
        step=CHUNK_SIZE-OVERLAP_SIZE
        for start in range(0, len(words), step):

            end = start + CHUNK_SIZE
            chunk_words = words[start:end]
            if not chunk_words:
                break

            chunk_text = " ".join(chunk_words)
            chunk = TextChunk(
                chunk_id=f"{nct_id}_chunk_{chunk_index}",
                nct_id=nct_id,
                chunk_text=chunk_text,
                chunk_index=chunk_index,
                source=source,
                word_count=len(chunk_words),
            )
            chunks.append(chunk)
            chunk_index+=1
            logger.info(
            f"Split complete | "
            f"nct_id={nct_id} | "
            f"total_words={len(words)} | "
            f"chunks={len(chunks)} | "
            f"chunk_size={CHUNK_SIZE} | "
            f"overlap={OVERLAP_SIZE}"
            )

            return chunks
