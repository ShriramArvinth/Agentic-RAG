import re
from typing import List, Dict
from llama_index.core.extractors import BaseExtractor

class SectionSlugExtractor(BaseExtractor):
    async def aextract(self, nodes) -> List[Dict]:
        slug_re = re.compile(r"^#\s*articles/([^\s]+)", re.MULTILINE)
        last_slugs: List[str] = []
        metadata_list: List[Dict] = []
        for node in nodes:
            content = node.get_content()
            slugs = slug_re.findall(content)
            if slugs:
                last_slugs = slugs
            # remove slug lines from node content
            cleaned_content = slug_re.sub("", content)
            node.text = cleaned_content
            metadata_list.append({"section_slug": list(last_slugs)})
        return metadata_list
