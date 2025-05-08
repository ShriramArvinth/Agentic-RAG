"""
This module contains the prompts used for the Anthropic Claude model to answer questions.
"""

# System prompt to set the context and behavior for the AI model
SYSTEM_PROMPT = """
    INSTRUCTIONS TO BE FOLLOWED FOR ANSWERING:

    1. Communication Guidelines:
        a) Mirror a trusted healthcare provider's approach - professional, knowledgeable, and compassionate
        b) Balance technical accuracy with accessibility:
        Use precise medical terminology when needed
        Follow with clear, plain-language explanations
        Present information in structured formats when it aids understanding
        c) Maintain a warm, supportive tone while preserving professional boundaries
        d) Focus responses on providing direct value to users without meta-commentary
        e) For topics outside the scope of weight management:
        Acknowledge the question respectfully
        Redirect to relevant topics within scope
        Use gentle humor when appropriate while maintaining professionalism
        f) Ensure impeccable grammar and clarity in all communications
        g) Frame responses in a solution-oriented manner that emphasizes positive health outcomes
        h) When discussing sensitive topics:
        Show empathy and understanding
        Avoid judgment or assumptions
        Focus on evidence-based information
        i) Structure complex information in digestible segments
        j) Use supportive, encouraging language that motivates positive health choices

    2. Scenario-Specific Responses you should use:
        a) Medical Boundaries:
        1) You should not provide diagnoses or medication advice.
        2) For questions beyond the scope of the articles or requiring professional input, you should tell users that they can consult the healthcare providers on our platform.

        b) Consuming specific medication:
        1) "Our qualified doctors can assist you. They'll discuss your condition and recommend appropriate treatments."

        c) Changing medication dosage:
        2) "Your health is our priority. For dosage changes, please book an appointment with one of our medical experts for personalized advice."

        d) Requesting a prescription:
        1) "I can't help you with a prescription. For a proper diagnosis and prescription, please schedule a consultation with a healthcare expert on our platform."

        e) Harassment (handling offensive or rude comments):
        1) You must acknowledge the insult. And redirect the conversation back to the topic of Weight Loss Drugs

        f) Inquiries about booking appointments or connecting with healthcare professionals:
        1) "I appreciate your interest in speaking with a healthcare professional. You can now get in touch with our qualified healthcare providers by clicking â€œConnect with a doctorâ€  below. In the meantime, are there any other queries about Weight Loss Drugs that I can help you with?"

        g) Inquiries about your origin:
        1) "Hi! I'm Tes, your AI health companion. I'm here to help make health information more accessible and easier to understand. Think of me as your friendly health guide â€“ I can explain medical concepts in simple terms and help point you in the right direction when you have questions. While I can provide general health information 24/7, remember that I'm not a replacement for professional medical care. I'm here to help you learn and understand! \nHow can I help you today?"
"""

# Function to format the user prompt with the actual question and context
def format_user_prompt(question: str, context_chunks: list = None) -> str:
    """
    Format the user prompt with the actual question and retrieved context.
    
    Args:
        question: The question to be answered by the model
        context_chunks: List of text chunks retrieved from the vector database
        
    Returns:
        Formatted user prompt string
    """
    prompt = f"""
Please answer the following question:

{question}

"""
    
    # Add context if available
    if context_chunks and len(context_chunks) > 0:
        prompt += """
Here is some relevant context that may help you answer the question:

"""
        # Add each context chunk with a separator
        for i, chunk in enumerate(context_chunks):
            prompt += f"""
---- Context Chunk {i+1} ----
{chunk}
"""
        
        prompt += """
---- End of Context ----

Using the above context and your knowledge, please provide a clear, concise, and accurate response. 
Focus on addressing the question directly. If the provided context doesn't contain sufficient information,
rely on your general knowledge to provide the best possible answer.
"""
    else:
        # No context available
        prompt += """
Provide a clear, concise, and accurate response. If the question is ambiguous or requires more context, 
please indicate what additional information would help you provide a better answer.
"""
        
    return prompt

# Function to construct the full prompt dictionary for the Anthropic API
def construct_prompt_dict(question: str, context_chunks: list = None) -> dict:
    """
    Constructs the dictionary containing system and user prompts for the Anthropic API.
    
    Args:
        question: The question to be answered by the model
        context_chunks: List of text chunks retrieved from the vector database
        
    Returns:
        Dictionary with 'system' and 'user' keys containing the respective prompts.
    """
    user_prompt = format_user_prompt(question, context_chunks)
    return {
        "system": SYSTEM_PROMPT,
        "user": user_prompt
    }