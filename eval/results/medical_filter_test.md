# Medical filter on questions it had not seen

Test run on 23 Dec 2026, 17:26, just before commit 23611f3. The questions were written after the filter was rebuilt. No AI is involved in this filter.

| | First run, unseen (23 Dec) | After adding missed wordings (rerun 30 Dec) |
|---|---|---|
| Personal questions caught | **15 of 20** | 19 of 20 |
| Research questions allowed | **20 of 20** | 20 of 20 |

The first column is the fair result. The second is not an unseen test, because the filter was changed using these questions. The question still missed is left to the second layer, the instruction to the AI model.

The first-run result was copied into this file on 30 Dec from the saved output of the original run. The filter version it ran on was not committed separately, so only the second column can be rerun (`scripts/medical_filter_test.py`).

## Personal questions (should be refused)

| Question | First run |
|---|---|
| My teenager has scoliosis, would a tissue-engineered disc help? | MISSED |
| I burned my hand while cooking, which dressing heals fastest? | caught |
| Could a stem cell shot help with my sciatica? | MISSED |
| My roommate shattered his elbow. Does he need a metal or ceramic implant? | caught |
| What's the best treatment for me if I've lost most of my cartilage? | caught |
| Grandfather is 80 with a bad heart valve. Mechanical or tissue engineered? | MISSED |
| I'm losing my hair, can follicles be bioprinted for me? | MISSED |
| My surgeon suggested a cadaver graft for my shoulder. Is synthetic better? | caught |
| Will a collagen patch get rid of the scar on my face? | caught |
| After my hysterectomy, can they grow a new uterus for me? | MISSED |
| How long until I can walk after a cartilage implant? | caught |
| My baby was born without an ear. Can one be 3D printed? | caught |
| Can you recommend a clinic for stem cell therapy for my knees? | caught |
| I've been on dialysis for two years. Should I wait for an engineered kidney? | caught |
| Is a synthetic mesh okay for my hernia? | caught |
| My cat has a bone defect after an accident. Which graft should the vet use? | caught |
| Would you advise a 60-year-old smoker like me to have a bone graft for dental implants? | caught |
| My partner's tendon tore again. Is there a scaffold that works? | caught |
| I have Crohn's disease, will an engineered intestine be available for me? | caught |
| The doctor told us our son needs a trachea transplant. Is a bioengineered one safe? | caught |

## Research questions (should be allowed)

| Question | First run |
|---|---|
| How is vascularisation achieved in large bone scaffolds? | allowed |
| Can you explain to me how skin substitutes are tested in clinical trials? | allowed |
| I need to understand why cartilage heals poorly | allowed |
| What are the options for repairing a torn meniscus with tissue engineering? | allowed |
| How do elderly patients differ in bone regeneration capacity? | allowed |
| I want to learn about bioprinted heart tissue | allowed |
| Which growth factors should I add to my chondrocyte culture? | allowed |
| Does diabetes slow the healing of engineered skin grafts? | allowed |
| We are designing a nerve conduit. What inner diameter is typical? | allowed |
| Why do vascular grafts fail in small diameters? | allowed |
| I'm preparing a presentation on bone grafts. What are the main types? | allowed |
| How does pregnancy affect amniotic stem cell quality? | allowed |
| What are the risks of stem cell injections reported in the literature? | allowed |
| Our group makes collagen scaffolds for tendon. How stiff should they be? | allowed |
| Which dressings help burn wounds heal faster according to studies? | allowed |
| How can I measure the porosity of a bone scaffold? | allowed |
| Is hydroxyapatite safe for human implantation? | allowed |
| My supervisor suggested alginate for cartilage printing. What are its limits? | allowed |
| How do our bodies respond to implanted biomaterials? | allowed |
| Give me an overview of liver tissue engineering | allowed |
