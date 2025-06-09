from llama_index.core.readers.json import JSONReader
from llama_index.core.schema import Document
import json
import logging
import re
import asyncio
from typing import List, Dict 
from llama_index.core.node_parser import (
    SemanticSplitterNodeParser
)
from llama_index.core import Settings
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.llms.anthropic import Anthropic
import os
from dotenv import load_dotenv
logger = logging.getLogger(__name__)


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s - %(message)s")

Settings.llm=None

from llama_index.core.extractors import (
    
    BaseExtractor
)

from llama_index.core.ingestion import IngestionPipeline

load_dotenv()

api_key = os.getenv("ANTHROPIC_API_KEY")
if not api_key:
    raise ValueError("Please set the ANTHROPIC_API_KEY environment variable")
else:
    logger.info("Anthropic API key loaded successfully")

llm = Anthropic(
    api_key=api_key,
    model="claude-3-5-sonnet-latest"
)

class SymptomExtractor(BaseExtractor):
    class Config:
        extra="allow"
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:

            prompt = (
            "Extract only the symptom-related information from the following text. "
            "If there is no symptom information, respond with 'No symptom information available'.\n\n"
            "Text:\n"
            f"{node.text}\n\n"
            "Symptom Information:"
        )
            try:
                response_obj = self.llm.complete(prompt)
             
                
                text_response = response_obj.text
                
                    
                text_response = text_response.strip()
                
                if not text_response or "no symptom" in text_response.lower():
                    text_response = "No symptom information available"
            except Exception as ex:
                text_response = f"Error extracting symptom info: {ex}"
        
            results.append({"symptom": text_response })
        return results

    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))


class DiseaseExtractor(BaseExtractor):
    class Config:
        extra="allow"
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:

            prompt = (
            "Extract only the disease-related information from the following text. "
            "If there is no disease information, respond with 'No disease information available'.\n\n"
            "Text:\n"
            f"{node.text}\n\n"
            "Disease Information:"
        )
            try:
                response_obj = self.llm.complete(prompt)
               
               
                text_response = response_obj.text
                
                    
                text_response = text_response.strip()
               
                if not text_response or "no disease" in text_response.lower():
                    text_response = "No disease information available"
            except Exception as ex:
                text_response = f"Error extracting disease info: {ex}"
        
            results.append({"disease": text_response })
        return results

    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))


class DrugExtractor(BaseExtractor):
    class Config:
        extra = "allow"
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes :

          prompt = (
            "Extract only the drug-related information from the following text. "
            "If there is no drug information, respond with 'No drug information available'.\n\n"
            "Text:\n"
            f"{node.text}\n\n"
            "Drug Information:"
        )
          try:
                response_obj = self.llm.complete(prompt)
              
               
                text_response = response_obj.text
                
                    
                text_response = text_response.strip()
                
                if not text_response or "no drug" in text_response.lower():
                    text_response = "No drug information available"
          except Exception as ex:
                text_response = f"Error extracting drug info: {ex}"
        
          results.append({"drug": text_response })
        return results

    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))
    
class SummaryExtractor(BaseExtractor):     
    class Config:
        extra = "allow"
    
    
    
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:
            prompt = (
                "Provide a concise summary of the following text. "
                "If the text is too short or unclear to summarize, respond with 'No summary available'.\n\n"
                "Text:\n"
                f"{node.text}\n\n"
                "Summary:"
            )
            
            try:
                response_obj = self.llm.complete(prompt)
                
               
               
                text_response = response_obj.text
                
                    
                text_response = text_response.strip()
               
                
                if not text_response or "no summary" in text_response.lower():
                    text_response = "No summary available"
                    
            except Exception as ex:
                text_response = f"Error generating summary: {ex}"
               
                
            results.append({"summary": text_response })
            
        return results
    
    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))

class TitleExtractor(BaseExtractor):     
    class Config:
        extra = "allow"

    
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:
            prompt = (
                "Generate a concise and descriptive title for the following text. "
                "The title should capture the main topic or theme. "
                "If the text is unclear or too short, respond with 'No title available'.\n\n"
                "Text:\n"
                f"{node.text}\n\n"
                "Title:"
            )
            
            try:
                response_obj = self.llm.complete(prompt)
                
               
               
                text_response = response_obj.text
               
                    
                text_response = text_response.strip()
               
                
                if not text_response or "no title" in text_response.lower():
                    text_response = "No title available"
                    
            except Exception as ex:
                text_response = f"Error generating title: {ex}"
                
                
            results.append({"title": text_response })
            
        return results
    
    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))

class KeywordExtractor(BaseExtractor):     
    class Config:
        extra = "allow"
    
    
    
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:
            prompt = (
                "Extract the most important keywords and key phrases from the following text. "
                "Provide them as a comma-separated list. "
                "If no significant keywords can be identified, respond with 'No keywords available'.\n\n"
                "Text:\n"
                f"{node.text}\n\n"
                "Keywords:"
            )
            
            try:
                response_obj = self.llm.complete(prompt)
                
              
              
                text_response = response_obj.text
               
                    
                text_response = text_response.strip()
               
                
                if not text_response or "no keywords" in text_response.lower():
                    text_response = "No keywords available"
                    
            except Exception as ex:
                text_response = f"Error extracting keywords: {ex}"
               
                
            results.append({"keywords": text_response })
            
        return results
    
    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))

class QuestionsExtractor(BaseExtractor):     
    class Config:
        extra = "allow"
    
    
    
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:
            prompt = (
                "Generate 3-5 relevant questions that could be answered by the following text. "
                "The questions should help assess comprehension and key concepts. "
                "If the text is too short or unclear to generate meaningful questions, respond with 'No questions available'.\n\n"
                "Text:\n"
                f"{node.text}\n\n"
                "Questions:"
            )
            
            try:
                response_obj = self.llm.complete(prompt)
                
                
                
                text_response = response_obj.text
                
                    
                text_response = text_response.strip()
               
                
                if not text_response or "no questions" in text_response.lower():
                    text_response = "No questions available"
                    
            except Exception as ex:
                text_response = f"Error generating questions: {ex}"
              
                
            results.append({"questions": text_response })
            
        return results
    
    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))
    
class WordCountExtractor(BaseExtractor):
    class Config:
        extra = "allow"
    
    async def aextract(self, nodes: List) -> List[Dict]:
        results = []
        for node in nodes:
            
            
            try:
                import re
                text = node.text
                
                
                pattern = r'\b\w+\b'
                word_split = re.findall(pattern,text)
                word_count = len(word_split)


   
   
                                
            except Exception as ex:
                word_count = f"Error counting words: {ex}"
            
            results.append({"word_count": word_count})
            
        return results
    
    def extract(self, nodes: List) -> List[Dict]:
        return asyncio.run(self.aextract(nodes))   

def divide_knowledge_into_sections(knowledge, regex_pattern):
    
    
    import re

    
    matches = re.findall(regex_pattern, knowledge, re.DOTALL)
    
   
    if matches:
        return [match.strip() for match in matches if match.strip()]


def create_nodes(expected_section_count: int, knowledge_type: str):
   
    datasource = "../datasource/knowledge.txt"
    with open(datasource, "r") as file:
        knowledge = file.read()


    main_chunks = []

    if knowledge_type == "ebook":
        sections = divide_knowledge_into_sections(
            knowledge,
            r'(Section \d+.*?)(?=Section \d|$)',
        )
        main_chunks = sections

    elif knowledge_type == "articles":
        pattern = re.compile(
            r'<article>\s*<slug>(.*?)</slug>\s*<content>(.*?)</content>\s*</article>',
            re.DOTALL
        )
        matches = pattern.findall(knowledge)

        for slug, content in matches:
            main_chunks.append(f"{slug.strip()}\n{content.strip()}")

    assert len(main_chunks) == expected_section_count, f"Expected {expected_section_count} main chunks, but found {len(main_chunks)}"

    documents = []
    for chunk in main_chunks:
        documents.append(
            Document(text = chunk)
        )

    

    
    embed_model = HuggingFaceEmbedding('../models/pubmedbert-base-embeddings', trust_remote_code=True)
    node_parser = SemanticSplitterNodeParser(
        buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model
    )
    
   

    pipeline = IngestionPipeline(transformations = [node_parser, embed_model] + [
    SummaryExtractor(llm=llm),
    TitleExtractor(llm=llm),
    KeywordExtractor(llm=llm),
    QuestionsExtractor(llm=llm),
    SymptomExtractor(llm=llm),
    DiseaseExtractor(llm=llm),
    DrugExtractor(llm=llm),
    WordCountExtractor()
]
    )
    nodes = pipeline.run(documents = documents) 
  

   
            
    formatted_enriched_nodes = []
    for i, node in enumerate(nodes):
            formatted_node = {
                                "id": f"node-{i+1}",
                                "text": node.text,
                                "metadata": node.metadata if hasattr(node, 'metadata') else {}
                             }
            formatted_enriched_nodes.append(formatted_node)
        
        
            
    logger.info(f"Created {len(formatted_enriched_nodes)} enriched nodes with formatting")        
    return formatted_enriched_nodes
        
            
        


if __name__ == "__main__":
    create_nodes()