from words import suffixes, industry_keywords
import pandas as pd
import difflib
import re
import datetime
import matplotlib.pyplot as plt

df = pd.read_csv("presales_data_sample.csv", dtype=str)


countries = df['main_country'].dropna().str.strip().str.lower().unique()

def clean_text(text):
    if pd.isna(text):
        return ''
    text = str(text).lower()
    text = re.sub(r'\(.*?\)', '', text)
    text = re.sub(r'[^a-zA-Z0-9\s]', '', text)
    for suffix in suffixes:
        text = re.sub(r'\b' + re.escape(suffix) + r'\b', '', text)
    for country in countries:
        text = re.sub(r'\b' + re.escape(country) + r'\b', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def industry_text(text):
    if pd.isna(text):
        return None
    candidate = text.lower()
    for industry, keywords in industry_keywords.items():
        for keyword in keywords:
            if keyword in candidate:
                return industry
    return None


def industry_score(row):
    input_industry = industry_text(row['input_company_name'])
    candidate = str(row['generated_business_tags']) + ' ' + str(row['main_business_category'])
    candidate_industry = industry_text(candidate)
    if not input_industry or not candidate_industry:
        return 0
    if input_industry == candidate_industry:
        return 1.0
    return -0.5


def similarity_score(row):
    def name_score(input_str,candidate):
        score = difflib.SequenceMatcher(None, input_str, candidate).ratio()
        input_words = set(input_str.split())
        candidate_words = set(candidate.split())
        len_ratio = min(len(input_words)/len(candidate_words), len(candidate_words)/len(input_words)) if input_words and candidate_words else 0
        if input_words and candidate_words and (input_words.issubset(candidate_words) or candidate_words.issubset(input_words)) and len_ratio > 0.4:
            score = max(score, 0.90)
        return score
    

    name_sim = name_score(row['cleaned_input_company'], row['cleaned_company'])
    

    company_names = ['company_legal_names', 'company_commercial_names']
    for comp in company_names:
        if pd.notna(row[comp]):
            for company in row[comp].split('|'):
                company = company.strip()
                if company:
                    company_sim = name_score(row['cleaned_input_company'], clean_text(company))
                    if company_sim > name_sim:
                        name_sim = company_sim


    
    input_country = row['input_main_country'].strip().lower() if pd.notna(row['input_main_country']) else ''
    input_region = row['input_main_region'].strip().lower() if pd.notna(row['input_main_region']) else ''
    input_city = row['input_main_city'].strip().lower() if pd.notna(row['input_main_city']) else ''


    locations = row['locations'].split('|') if pd.notna(row['locations']) else []
    location_parts = [str(row[col]) for col in ['main_city', 'main_region', 'main_country'] if pd.notna(row[col])]
    main_location = " ".join(location_parts).strip().lower()
    if main_location:
        locations.append(main_location)
    location_sim = 0
    for location in locations:
        location = location.strip().lower()
        per_location_sim = 0
        if location:
            if input_city and input_city in location:
                per_location_sim = 1
            elif input_region and input_region in location:
                per_location_sim = 0.7
            elif input_country and input_country in location:
                per_location_sim = 0.5
        if per_location_sim > location_sim:
            location_sim = per_location_sim


    in_cc = row['input_main_country_code'].strip().lower() if pd.notna(row['input_main_country_code']) else ''
    main_cc = row['main_country_code'].strip().lower() if pd.notna(row['main_country_code']) else ''
    if in_cc and main_cc and in_cc == main_cc:
        location_sim = 1
    
    ind_sim = industry_score(row)

    return  0.6 * name_sim + 0.3 * location_sim + 0.1 * ind_sim



df['cleaned_input_company'] = df['input_company_name'].apply(clean_text)
df['cleaned_company'] = df['company_name'].apply(clean_text)
df['similarity'] = df.apply(similarity_score, axis=1)


best_candidates = df.loc[df.groupby('input_row_key')['similarity'].idxmax()].copy()
THRESHOLD = 0.7
resolved = best_candidates[best_candidates['similarity'] >= THRESHOLD].copy()
unresolved = best_candidates[best_candidates['similarity'] < THRESHOLD].copy()

f = open("unresolved_report.txt", "w")
if not unresolved.empty:
    f.write(f"Detected {len(unresolved)} unresolved matches out of {len(df)} total rows.\n")
    for _, row in unresolved.iterrows():
        f.write(f" - Input: {row['input_company_name']} \n\t| Best Match: {row['company_name']} (Score: {row['similarity']:.2f})\n")
f.close()

dup_groups = resolved.groupby('veridion_id').filter(lambda x: len(x) > 1)

f = open("duplicates_report.txt", "w")
if not dup_groups.empty:
    f.write(f"Detected {len(dup_groups.groupby('veridion_id'))} global entities with multiple branches.")
    for vid, group in dup_groups.groupby('veridion_id'):
        f.write(f" - Global Entity: {group['company_name'].iloc[0]} ({vid})\n")
        f.write(f"   -> Client branches: {group['input_company_name'].tolist()}\n")
f.close()


esg_keywords = ['esg', 'sustainability', 'sustainable', 'environment', 'green', 'renewable', 'solar', 'wind', 'carbon']
def check_esg(row):
    text = f"{row['generated_business_tags']} {row['business_tags']} {row['generated_description']}".lower()
    for kw in esg_keywords:
        if kw in text:
            return True
    return False

resolved['esg_flag'] = resolved.apply(check_esg, axis=1)



ref_date = pd.to_datetime(datetime.datetime.now()).tz_localize('UTC')
resolved['last_updated_dt'] = pd.to_datetime(resolved['last_updated_at'], errors='coerce')
resolved['is_outdated'] = (ref_date - resolved['last_updated_dt']).dt.days > 365


mismatch = (resolved['input_main_country_code'] != resolved['main_country_code']) & resolved['main_country_code'].notna()


def extract_industries(row):
    input_industry = industry_text(row['input_company_name'])
    candidate_text = str(row['generated_business_tags'] if pd.notna(row['generated_business_tags']) else "") + " " + str(row['main_business_category'] if pd.notna(row['main_business_category']) else "")
    candidate_industry = industry_text(candidate_text)
    return input_industry, candidate_industry


resolved[['input_ind', 'cand_ind']] = resolved.apply(lambda row: pd.Series(extract_industries(row)), axis=1)

industry_mismatch_count = ((resolved['input_ind'].notna()) & (resolved['cand_ind'].notna()) & (resolved['input_ind'] != resolved['cand_ind'])).sum()


final_cols = ['input_row_key', 'veridion_id', 'company_name', 'main_country_code', 'revenue', 'employee_count','year_founded' ,'website_url', 'esg_flag', 'is_outdated']
resolved[final_cols].to_csv("final_curated_database.csv", index=False)






fig, axes = plt.subplots(1, 2, figsize=(14, 6))
axes[0].bar(['Resolved', 'Unresolved'], [len(resolved), len(unresolved)], color=['forestgreen', 'indianred'])
axes[0].set_title('Match Status Counts')
axes[0].set_ylabel('Number of Rows')
for i, v in enumerate([len(resolved), len(unresolved)]):
    axes[0].text(i, v + len(df)*0.01, str(v), ha='center')

metrics = ['revenue', 'employee_count', 'year_founded', 'website_url']
fill_rates = [resolved[m].replace(['nan', ''], pd.NA).notna().mean() * 100 for m in metrics]

axes[1].bar(metrics, fill_rates, color='steelblue')
axes[1].set_title('Column Fill Rates (Resolved Matches)')
axes[1].set_ylabel('Fill Rate (%)')
axes[1].set_ylim(0, 100)
for i, v in enumerate(fill_rates):
    axes[1].text(i, v + 2, f"{v:.1f}%", ha='center')

plt.tight_layout()
plt.savefig("match_analysis.png")



fig2, ax2 = plt.subplots(figsize=(6, 5))
mismatches = [mismatch.sum(), industry_mismatch_count]
labels = ['Location Mismatches', 'Industry Mismatches']
ax2.bar(labels, mismatches, color='coral')
ax2.set_title('Mismatch Counts in Resolved Data')
ax2.set_ylabel('Number of Mismatches')
for i, v in enumerate(mismatches):
    ax2.text(i, v + max(mismatches)*0.01 + 0.1, str(v), ha='center')

plt.tight_layout()
plt.savefig("mismatch_analysis.png")


fig3, ax3 = plt.subplots(figsize=(6, 5))
esg_counts = resolved['esg_flag'].value_counts()
if True not in esg_counts: 
    esg_counts[True] = 0
if False not in esg_counts: 
    esg_counts[False] = 0

ax3.pie([esg_counts[False], esg_counts[True]], 
        labels=['Non-ESG', 'ESG Compliant'], 
        autopct='%1.1f%%', 
        colors=['#cccccc', '#2ca02c'], 
        startangle=90, explode=(0, 0.1))
ax3.set_title('Distribution of ESG Compliant Suppliers')
plt.tight_layout()
plt.savefig("esg_analysis.png")


fig4, ax4 = plt.subplots(figsize=(6, 5))
outdated_counts = resolved['is_outdated'].value_counts()
if True not in outdated_counts: 
    outdated_counts[True] = 0
if False not in outdated_counts: 
    outdated_counts[False] = 0

ax4.pie([outdated_counts[False], outdated_counts[True]], 
        labels=['Updated', 'Outdated'], 
        autopct='%1.1f%%', 
        colors=['#1f77b4', '#d62728'], 
        startangle=90, explode=(0, 0.1))
ax4.set_title('Data Freshness Analysis')
plt.tight_layout()
plt.savefig("data_freshness_analysis.png")