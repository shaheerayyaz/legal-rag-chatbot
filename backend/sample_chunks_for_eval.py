import json
import glob

# Deliberately curated, not random -- picked to cover:
# 1. Sections already confirmed correct in this session (Rent Restriction 17/18, etc.)
# 2. The Shops & Establishment "Provincial Government" enforcement question
# 3. Both Industrial Relations Schedules (worker rights, public utility services)
# 4. Standing Orders' Schedule (worker classification)
# 5. Contract Act sections spanning multiple chapters (formation, agency, bailment)
# 6. At least one Definitions section per Act, to check cross-reference retrieval
# 7. A few sections NOT yet seen this session, for genuine fresh coverage

TARGETS = {
    "rent_restriction_2001_chunks.jsonl": None,  # dump ALL -- small Act
    "consumers_protection_1995_chunks.jsonl": None,  # dump ALL -- small Act

    "contract_act_1872_chunks.jsonl": [
        "contract_act_1872_s2_a",          # Definitions -- cross-reference test
        "contract_act_1872_s10",           # what agreements are contracts (Ch I-VI)
        "contract_act_1872_s16_a",         # bug #2: amendment-bracketed section (undue influence)
        "contract_act_1872_s25_a",         # already seen this session, void agreements
        "contract_act_1872_s56_a",           # frustration/impossibility -- untested chapter area
        "contract_act_1872_s73_c",           # damages for breach -- common real-world query
        "contract_act_1872_s124",          # Indemnity (Ch VIII)
        "contract_act_1872_s126",          # Guarantee (Ch VIII) -- untested
        "contract_act_1872_s148",          # Bailment (Ch IX)
        "contract_act_1872_s172",          # Pledge, within Bailment -- untested
        "contract_act_1872_s182",          # Agency (Ch X)
        "contract_act_1872_s201",          # Termination of agency -- untested
    ],

    "industrial_relations_2012_chunks.jsonl": [
        "industrial_relations_2012_s1",
        "industrial_relations_2012_s2_b",  # Definitions sub-part
        "industrial_relations_2012_s17",   # already seen this session (trade union transfer)
        "industrial_relations_2012_s31_b",   # untested -- collective bargaining agent, core topic
        "industrial_relations_2012_s44_b",   # untested -- unfair labour practices, likely real query
        "industrial_relations_2012_sPublic Utility Services, Item 1",  # Schedule-I
        "industrial_relations_2012_sRights and Duties, Worker Item b",  # Schedule-II, worker side
        "industrial_relations_2012_sRights and Duties, Worker Item d",
        "industrial_relations_2012_sRights and Duties, Employer Item a",  # Schedule-II, employer
                                            # side -- bug #7 collision check, not yet sampled
    ],

    "standing_orders_1968_chunks.jsonl": [
        "standing_orders_1968_ssch1_a",    # Schedule, worker classification
        "standing_orders_1968_ssch2A",     # Schedule, terms of service in writing
        "standing_orders_1968_ssch5",      # Schedule, wage rate publication
    ],

    "shops_establishment_1969_chunks.jsonl": [
        "shops_establishment_1969_s19",    # termination notice -- real-world query
        "shops_establishment_1969_s12_a",  # wage delay claims
        "shops_establishment_1969_s25",    # "Provincial Government" enforcement question --
                                            # the SOURCES.md interpretive-note test case
    ],

    "factories_act_1934_chunks.jsonl": [
        "factories_act_1934_s2_a",         # Definitions sub-part
        "factories_act_1934_s33D",         # already selected
        "factories_act_1934_s47_b",        # already selected
        "factories_act_1934_s49C",         # already selected, holiday pay
        "factories_act_1934_s51",          # untested -- working hours, likely real query
        "factories_act_1934_s67",          # untested -- named in bug #8's false-positive
                                            # (cross-reference "section 67") -- worth checking
                                            # this section's own chunk is intact and correctly bounded
        "factories_act_1934_s82",          # "Repealed" edge case from earlier scan
    ],
}

with open("eval_sample_output.txt", "w", encoding="utf-8") as out:
    for filename, wanted_ids in TARGETS.items():
        path = f"../data/processed/{filename}"
        out.write(f"\n{'='*80}\n{filename}\n{'='*80}\n")
        for line in open(path, encoding="utf-8"):
            c = json.loads(line)
            if wanted_ids is None or c["chunk_id"] in wanted_ids:
                out.write(f"\n--- {c['chunk_id']} | {c['act_name']} Section {c['section_number']} ---\n")
                out.write(f"Title: {c['section_title']}\n")
                out.write(f"Text: {c['text']}\n")

print("Done. Output written to eval_sample_output.txt")