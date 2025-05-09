import os
import json
import pandas as pd

# Load JSON (replace path if needed)
with open('/home/icliniq/evaluation-project/data.json', 'r', encoding='utf-8') as f:
    json_data = json.load(f)

# Output directory (ensure this exists)
output_dir = '/home/icliniq/evaluation-project/output'
os.makedirs(output_dir, exist_ok=True)  # Ensure output directory exists

# List to hold all rows
all_rows = []

# Process each article
for article in json_data['data'].get('article', []):
    legacy_id = article.get('legacyId')
    faq_data = article.get('frequentlyAskedQuestions', {}).get('frequentlyAskedQuestions', [])

    # Collect FAQs in the desired structure
    faq_list = []
    for faq in faq_data:
        faq_list.append({
            'question': faq.get('question', ''),
            'answer': faq.get('answer', '')
        })
    
    # Append the data along with legacyId
    for faq in faq_list:
        all_rows.append({
            'legacyId': legacy_id,
            'question': faq['question'],
            'answer': faq['answer']
        })

# Create a DataFrame
df_all = pd.DataFrame(all_rows, columns=['legacyId', 'question', 'answer'])

# Save to one CSV
output_path = os.path.join(output_dir, '/home/icliniq/evaluation-project/all_faqs.csv')
df_all.to_csv(output_path, index=False)

print(f"✅ Combined FAQ CSV created at: {output_path}")
