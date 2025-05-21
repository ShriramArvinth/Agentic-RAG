import time
from typing import Annotated
import requests
from dataclasses import dataclass
from typing_extensions import TypedDict
from operator import add
from dotenv import load_dotenv 
import os
import requests.exceptions
import json
from dataclasses import asdict
from prompt_builder import construct_prompt_dict

load_dotenv()

# define custom exception classes
class RetryFailureError(Exception):
    """Custom exception for retry failures."""

@dataclass
class message_item:
    type: str
    content: dict[str, str]

    def to_dict(self):
        return asdict(self)

class State(TypedDict): 
    messages: Annotated[list[message_item], add]
    retriever_results: Annotated[list[message_item], add]

import time
from typing import Annotated
import requests
from dataclasses import dataclass
from typing_extensions import TypedDict
from operator import add
from dotenv import load_dotenv 
import os
import requests.exceptions
import json
from anthropic import Anthropic
from textwrap import dedent
from dataclasses import asdict
from prompt_builder import construct_prompt_dict

load_dotenv()

@dataclass
class message_item:
    type: str
    content: dict[str, str]

    def to_dict(self):
        return asdict(self)

class State(TypedDict): 
    messages: Annotated[list[message_item], add]
    retriever_results: Annotated[list[message_item], add]

def hypothetical_document_embeddings(state: State):
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got: {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]

        client = Anthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
        )

        # add in some context about the knowledge base for hypothetical document embeddings
        medical_kb_base_info = dedent(f"""
            This knowledge base primarily covers:
            - **Conditions:** Obesity (types, causes, symptoms, health risks - Type 2 Diabetes, Hypertension, Heart Disease, Stroke, Metabolic Syndrome, Fatty Liver, Cancers, Mental Health, Sexual Health, Fertility, Pregnancy, Asthma, Sleep Apnea, Osteoarthritis, Gout, Kidney Disease, Multiple Sclerosis), Being Overweight.
            - **Measurements:** Body Mass Index (BMI), Waist-to-Height Ratio.
            - **Treatments & Strategies:** Lifestyle Management (Diet Therapy, Physical Activity, Behavioral Therapy, Sleep, Stress), Pharmacotherapy (Weight Loss Drugs), Surgical Interventions (Bariatric Surgery), Counseling.
            - **Weight Loss Drug Types/Mechanisms:** Appetite Suppressants, Metabolic Modulators, Fat Absorption Inhibitors, Thermogenic Agents, GLP-1 Receptor Agonists, GIP Receptor Agonists, Amylin Receptor Agonists, Triple Agonists (GLP-1/GIP/GCG), SGLT-2 Inhibitors.
            - **Specific Prominent Weight Loss Drugs:** Orlistat, Phentermine, Topiramate, Semaglutide (Wegovy, Ozempic, Rybelsus), Tirzepatide (Mounjaro, Zepbound), Liraglutide (Saxenda), Naltrexone-Bupropion (Contrave), Setmelanotide (Imcivree).
            - **Drug Considerations:** Side Effects (Gastrointestinal, Headache, Fatigue, Mood, Cardiovascular, Liver/Kidney), Drug Interactions, Contraindications (Pregnancy, Lactation, specific conditions), Long-Term Use, Nutritional Deficiencies, Cost, Insurance Coverage, FDA Approval/Recall.
            - **Related Factors:** Genetics, Hormones (Leptin, Ghrelin, Insulin, Cortisol, GLP-1, GIP, GCG, Amylin), Sleep Patterns, Environmental Factors, Psychological Factors, Fertility.                                           
        """)

        hyde_prompt = dedent(f"""
            You are a highly knowledgeable assistant specializing in medical and health-related topics. Your task is to generate a clear, concise, and accurate response to the user's query based on the provided knowledge base.

            Medical Knowledge Base Key Concepts:
            --- Concepts Start ---
            {medical_kb_base_info}
            --- Concepts End ---

            User Query: "{query}"

            Output in JSON format with keys:
            "hyde_query":  (string). 

            Do not annotate your response with \'\'\'json or anything else.
        """)

        response = client.messages.create(
            model="claude-3-5-haiku-latest",
            max_tokens=1024,
            system=[
                {
                    "type": "text",
                    "text": "You are a helpful assistant" + "\n",
                },
            ],
            messages=[{
                "role": "user",
                "content": hyde_prompt,
            }],
            stream=False
        )

        try:
            hyde_query = json.loads(response.content[0].text)["hyde_query"]
        except (KeyError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to parse hyde query from response: {str(e)}")

        return {
            "retriever_results": [
                message_item(
                    type="hyde_response",
                    content={
                        "hyde_query": hyde_query,
                    }
                )
            ]
        }

    except Exception as e:
        print(f"An error occurred during hypothetical document embeddings: {str(e)}")
        raise e
        # print(traceback.format_exc())
        # return {
            # "messages": [
                # message_item(
                    # type="hypothetical_document_embeddings_error",
                    # content={
                        # "error": error_message,
                    # }
                # )
            # ]
        # }

def query_enrichment(state: State):
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]

        client = Anthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
        )

        # add in some context about the knowledge base for query enrichment
        medical_kb_base_info = dedent(f"""
            This knowledge base primarily covers:
            - **Conditions:** Obesity (types, causes, symptoms, health risks - Type 2 Diabetes, Hypertension, Heart Disease, Stroke, Metabolic Syndrome, Fatty Liver, Cancers, Mental Health, Sexual Health, Fertility, Pregnancy, Asthma, Sleep Apnea, Osteoarthritis, Gout, Kidney Disease, Multiple Sclerosis), Being Overweight.
            - **Measurements:** Body Mass Index (BMI), Waist-to-Height Ratio.
            - **Treatments & Strategies:** Lifestyle Management (Diet Therapy, Physical Activity, Behavioral Therapy, Sleep, Stress), Pharmacotherapy (Weight Loss Drugs), Surgical Interventions (Bariatric Surgery), Counseling.
            - **Weight Loss Drug Types/Mechanisms:** Appetite Suppressants, Metabolic Modulators, Fat Absorption Inhibitors, Thermogenic Agents, GLP-1 Receptor Agonists, GIP Receptor Agonists, Amylin Receptor Agonists, Triple Agonists (GLP-1/GIP/GCG), SGLT-2 Inhibitors.
            - **Specific Prominent Weight Loss Drugs:** Orlistat, Phentermine, Topiramate, Semaglutide (Wegovy, Ozempic, Rybelsus), Tirzepatide (Mounjaro, Zepbound), Liraglutide (Saxenda), Naltrexone-Bupropion (Contrave), Setmelanotide (Imcivree).
            - **Drug Considerations:** Side Effects (Gastrointestinal, Headache, Fatigue, Mood, Cardiovascular, Liver/Kidney), Drug Interactions, Contraindications (Pregnancy, Lactation, specific conditions), Long-Term Use, Nutritional Deficiencies, Cost, Insurance Coverage, FDA Approval/Recall.
            - **Related Factors:** Genetics, Hormones (Leptin, Ghrelin, Insulin, Cortisol, GLP-1, GIP, GCG, Amylin), Sleep Patterns, Environmental Factors, Psychological Factors, Fertility.                                           
        """)
        
        query_enrichment_prompt = dedent(f"""
            You are a medical query enrichment assistant.
            Your task is to analyze a user's medical question in the context of the provided overview of medical concepts.
            Using the user's original query and the terminology/topics from the "Medical Knowledge Base Key Concepts" overview, generate ONE single, optimized search query string.
            This optimized query should use relevant medical terms that will improve the chances of finding highly related documents in a medical knowledge base covering these concepts.
            DO NOT answer the original user query directly.
            DO NOT include any conversational text, explanations, or formatting outside of the specified JSON structure.

            while giving this prompt, give the related symptoms, dieseases, and the drugs -- at the end of the day, the enriched query should contain these information.

            Medical Knowledge Base Key Concepts:
            --- Concepts Start ---
            {medical_kb_base_info}
            --- Concepts End ---

            User Query: "{query}"

            Output in JSON format with keys:
            "enriched_query":  (string). 

            Do not annotate your response with \'\'\'json or anything else.
        """)

        response = client.messages.create(
            model = "claude-3-5-haiku-latest",
            max_tokens = 1024,
            system=[
                {
                    "type": "text",
                    "text": "You are a helpful assistant" + "\n",
                },
            ],
            messages=[{
                "role": "user",
                "content": query_enrichment_prompt, 
            }],
            stream = False
        )
        
        try:
            enriched_query = json.loads(response.content[0].text)["enriched_query"]
        except (KeyError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to parse enriched query from response: {str(e)}")

        return {
            "retriever_results": [
                message_item(
                    type="query_enrichment_response",
                    content={
                        "enriched_query": enriched_query,
                    }
                )
            ]
        }

    except Exception as e:
        print(f"An error occurred during query enrichment: {str(e)}")
        raise e
        # print(traceback.format_exc())
        # return {
            # "messages": [
                # message_item(
                    # type="query_enrichment_error",
                    # content={
                        # "error": error_message,
                    # }
                # )
            # ]
        # }

def combine_hyde_and_enriched_query(state: State):
    try:
        hyde_query = None
        enriched_query = None
        
        # Extract both modifications from retriever_results
        for result in state.get("retriever_results", []):
            if result.type == "hyde_response":
                hyde_query = result.content.get("hyde_query")
            elif result.type == "query_enrichment_response":
                enriched_query = result.content.get("enriched_query")
        
        # Check if have both query types are missing (because the previous super step can continue without an 
        # error even if one modification is successful)
        if not hyde_query and not enriched_query:
            raise ValueError(f"Neither HYDE nor enriched query found in state. Retriever results found: {state.get('retriever_results', [])}")
        
        # If one is missing, use the other one
        if not hyde_query:
            combined_query = enriched_query
            source = "enriched_query_only"
        elif not enriched_query:
            combined_query = hyde_query
            source = "hyde_query_only"
        else:
            combined_query = f"{hyde_query} \n\n {enriched_query}"
            source = "combined"
        
        return {
            "messages": [
                message_item(
                    type="hyde_and_query_enrichment_response",
                    content={
                        "combined_query": combined_query,
                        "source": source,
                        "hyde_query": hyde_query,
                        "enriched_query": enriched_query
                    }
                )
            ]
        }
    except Exception as e:
        print(f"An error occurred during combining HYDE and enriched queries: {str(e)}")
        raise e
        # print(traceback.format_exc())
        # return {
            # "messages": [
                # message_item(
                    # type="hyde_and_query_enrichment_error",
                    # content={
                        # "error": error_message,
                    # }
                # )
            # ]
        # }

def retriever_service(state: State):
    max_retries = 3
    retry_delay = 2
    
    try: 
        assert state["messages"][-1].type == "hyde_and_query_enrichment_response", (
            f"Retriever service expects hyde_and_query_enrichment_response, but received {state['messages'][-1].type}."
        )

        # make sure that the query modification was successful
        if "combined_query" not in state["messages"][-1].content:
            print(f"Expected key 'combined_query', but found keys: {list(state['messages'][-1].content.keys())}")
            raise KeyError("combined_query")

        query = state["messages"][-1].content["combined_query"]
        retriever_url = os.getenv("RETRIEVER_URL")

        retry_count = 0
        last_exception = None
        
        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=retriever_url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "query": query,
                        "embedding_model": "pubmedbert-base-embeddings",
                        "top_k": 5,
                        "collection_name": "Weight_loss_drugs_test"
                    }, timeout=30
                )
                response.raise_for_status()
                data = response.json()
                return {
                    "messages": [
                        message_item(
                            type="retriever_response",
                            content={
                                "chunks": data["chunks"],
                            }
                        )
                    ]
                }
            except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    print(f"Retry {retry_count}/{max_retries} for retriever service after error: {str(e)}")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    break
        
        # All retries failed
        raise RetryFailureError(f"Retriever service failed after {max_retries} retries: {str(last_exception)}")
    
    except Exception as e: 
        print(f"An error occured in the retriever service.")
        raise e
        # return {
            # "messages": [
                # message_item(
                    # type="retriever_error",
                    # content={
                        # "error": f"An error occurred during retriever processing: {str(e)}",
                    # }
                # )
            # ]
        # }

def prompt_constructor_service(state: State):
    try:
        assert state["messages"][-1].type == "retriever_response", (
            f"Expected type is retriever_response, but received {state['messages'][-1].type}."
        )

        chunks = state["messages"][-1].content["chunks"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        question = user_input_message.content["query"]

        prompt_dict = construct_prompt_dict(question, chunks)

        return {
            "messages": [
                message_item(
                    type="prompt_constructed",
                    content={
                        "prompt_dict": prompt_dict, 
                    }
                )
            ]
        }

    except Exception as e:
        print(f"An error occurred during prompt construction: {str(e)}")
        raise e
        # print(error_message)
        # return {
            # "messages": [
                # message_item(
                    # type="prompt_construction_error",
                    # content={
                        # "error": error_message,
                    # }
                # )
            # ]
        # }

def answer_service(state: State):
    max_retries = 3
    retry_delay = 2  

    try:
        assert state["messages"][-1].type == "prompt_constructed", (
            f"Answer service expects 'prompt_constructed' message type, "
            f"but received {state['messages'][-1].type}."
        )

        if "prompt_dict" not in state["messages"][-1].content:
            raise KeyError(f"'prompt_dict' key not found in the content of 'prompt_constructed' message. Found keys: {list(state['messages'][-1].content.keys())}")

        prompt_dict = state["messages"][-1].content["prompt_dict"]
        answer_url = os.getenv("ANSWER_URL")
        if not answer_url:
            raise ValueError("ANSWER_URL environment variable is not set or empty.")

        retry_count = 0
        last_exception = None

        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=answer_url,
                    headers={"Content-Type": "application/json"},
                    json={"prompt_dict": prompt_dict}, 
                    timeout=30  
                )
                response.raise_for_status()  
                data = response.json()       

                if "answer" not in data:
                    raise KeyError("Key 'answer' not found in the response from answer service API.")

                return {
                    "messages": [
                        message_item(
                            type="answer_response",
                            content={"answer": data["answer"]}
                        )
                    ]
                }
            except (requests.exceptions.RequestException, json.JSONDecodeError, KeyError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    print(f"Retry {retry_count}/{max_retries} for answer service after error: {str(e)}")
                    time.sleep(retry_delay)
                    retry_delay *= 2  
                else:
                    break 

        raise ValueError(f"Answer service failed after {max_retries} retries: {str(last_exception)}")

    except Exception as e:
        print(f"An error occurred in the answer service.") 
        raise e 
        # return {
        #     "messages": [
        #         message_item(
        #             type="answer_error",
        #             content={
        #                 "error": f"An error occurred during answer generation: {str(e)}",
        #             }
        #         )
        #     ]
        # }