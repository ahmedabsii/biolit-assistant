# Retrieval check (no LLM)

- Model: `BAAI/bge-small-en-v1.5`, top-5, chunks 300 words / 50 overlap
- **Hit rate: 10/10 = 100%** (gate ≥ 80%: PASS)

| ID | Question | Expected | Rank | Top-1 retrieved |
|---|---|---|---|---|
| R01 | How can titanium dioxide nanofibres on implants be modified to kill bacteria under light while still supporting bone formation? | PMC7479592 | 1 | PMC7479592: Graphdiyne-modified TiO2 nanofibers with osteoinductive and  |
| R02 | Does covalently crosslinking oxidised alginate with gelatin improve fibroblast attachment and growth compared with plain alginate? | PMC4182442 | 1 | PMC4182442: Evaluation of fibroblasts adhesion and proliferation on algi |
| R03 | Can exosomes from bone marrow stem cells protect joints against osteoarthritis by changing how synovial macrophages polarise? | PMC7803581 | 1 | PMC7803581: Bone marrow mesenchymal stem cell-derived exosomes prevent o |
| R04 | How can ultrasound standing waves be used to align muscle cells and build anisotropic muscle tissue? | PMC6386124 | 1 | PMC6386124: Engineering Anisotropic Muscle Tissue using Acoustic Cell Pa |
| R05 | How does the donor's age affect bone and fat differentiation of human adipose-derived stem cells? | PMC4515302, PMC3895760 | 1 | PMC4515302: The Effect of Age on Osteogenic and Adipogenic Differentiati |
| R06 | What happens to embryonic stem cells treated with BMP-2 in terms of cartilage, bone and fat lineage induction? | PMC548146 | 1 | PMC548146: Induction of chondro-, osteo- and adipogenesis in embryonic  |
| R07 | Why do poloxamer gels flow at room temperature but gel at body temperature, and how is this used for drug delivery? | PMC6955690 | 1 | PMC6955690: Poloxamer Hydrogels for Biomedical Applications |
| R08 | Do the sex and age of the donor change how bone marrow mesenchymal stromal cells function? | PMC3694028 | 1 | PMC3694028: Phenotype, donor age and gender affect function of human bon |
| R09 | What role do reactive oxygen species play as signalling molecules when expanding and differentiating stem cells in culture? | PMC4530287 | 1 | PMC4530287: Controlling Redox Status for Stem Cell Survival, Expansion,  |
| R10 | What is cell electrospinning, and do living cells survive being spun directly into fibres? | PMC6940787 | 1 | PMC6940787: Cell-Electrospinning and Its Application for Tissue Engineer |
