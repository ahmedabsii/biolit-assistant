# Retrieval check (no LLM)

- Model: `BAAI/bge-small-en-v1.5`, top-5, chunks 300 words / 50 overlap
- **Hit rate: 21/23 = 91%** (gate ≥ 80%: PASS)

| ID | Question | Expected | Rank | Top-1 retrieved |
|---|---|---|---|---|
| F1 | What are the advantages of adipose tissue as a source of mesenchymal stem cells? | PMC3345279, PMC4515302, PMC3895760 | miss | PMC11204188: Role of Adipose-Derived Mesenchymal Stem Cells in Bone Regen |
| F2 | How does cell electrospinning work, and do the cells remain viable afterwards? | PMC6940787 | 1 | PMC6940787: Cell-Electrospinning and Its Application for Tissue Engineer |
| C1 | How do natural and synthetic biopolymers compare as scaffold materials for tissue engineering? | PMC8037451 | 2 | PMC6313369: New generation of bioreactors that advance extracellular mat |
| C2 | Compare chitosan and gelatin as scaffold materials. What are the main strengths and weaknesses of each? | PMC6770583, PMC6336672 | miss | PMC8625597: Chitosan as an Underrated Polymer in Modern Tissue Engineeri |
| F3 | What happens to bone formation when BMP-2 and alendronate are released one after the other from a collagen-hydroxyapatite scaffold? | PMC7804460 | 1 | PMC7804460: Sequential dual-drug delivery of BMP-2 and alendronate from  |
| F4 | How quickly does poly(ε-caprolactone) multifilament yarn degrade in physiological saline at body temperature? | PMC10536568 | 1 | PMC10536568: Degradation of Poly(ε-caprolactone) Resorbable Multifilament |
| F5 | How can a polydopamine coating make a bone scaffold both promote bone formation and suppress osteoclasts? | PMC9106696 | 5 | PMC4993928: Polydopamine-Assisted Surface Modification for Bone Biosubst |
| F6 | What are the properties of electrospun PLCL/silk fibroin nanofibres loaded with oregano essential oil? | PMC6724023 | 1 | PMC6724023: Physico-Chemical and Biological Evaluation of PLCL/SF Nanofi |
| F7 | How can an injectable gelatin network crosslinked with metal ions and tea polyphenols help diabetic wounds heal? | PMC10916639 | 1 | PMC10916639: Facile General Injectable Gelatin/Metal/Tea Polyphenol Doubl |
| F8 | How can a centrifugal heart-on-a-chip device standardise the production of cardiac microtissues from induced pluripotent stem cells? | PMC6535963 | 1 | PMC6535963: User-Friendly and Parallelized Generation of Human Induced P |
| F9 | How do small amounts of gold nanoparticles added to type I collagen affect mesenchymal stem cells? | PMC4122411 | 1 | PMC4122411: In vitro study of a novel nanogold-collagen composite to enh |
| F10 | Do olfactory ensheathing cells inside a conductive carbon-nanotube nanofibre conduit improve peripheral nerve regeneration? | PMC4437686 | 1 | PMC4437686: Neuroregenerative effects of olfactory ensheathing cells tra |
| F11 | Does seeding dental pulp or periodontal ligament cells onto nano-hydroxyapatite-coated silk scaffolds improve healing of skull defects in rabbits? | PMC4552159 | 1 | PMC4552159: Regeneration of rabbit calvarial defects using cells-implant |
| F12 | What effect does adding nano-hydroxyapatite have on the porosity of freeze-dried dextran-chitosan scaffolds? | PMC6093882 | 1 | PMC6093882: Improvement of physico-chemical properties of dextran-chitos |
| F13 | How does the concentration of β-glycerophosphate affect odontoblast-like differentiation of dental pulp stem cells? | PMC6269000 | 1 | PMC6269000: Modulation of the differentiation of dental pulp stem cells  |
| F14 | How can wavy surface topography on photo-patterned materials guide the collective migration of epithelial cells? | PMC7501301 | 1 | PMC7501301: Azobenzene-based sinusoidal surface topography drives focal  |
| F15 | Which cell sources are used in cell transplantation approaches for retinal degeneration, and why are scaffolds needed? | PMC8896578 | 1 | PMC8896578: Tissue Engineering Strategies for Retina Regeneration |
| C3 | How do different commercial hydrogel bioinks compare for the viability and differentiation of 3D-bioprinted myoblasts? | PMC9311434 | 1 | PMC9311434: Myoblast 3D bioprinting to burst in vitro skeletal muscle di |
| C4 | For tendon-bone junction scaffolds, how do braided PLA yarns with round fibres compare with yarns whose fibres have deep grooves? | PMC6521458 | 1 | PMC6521458: Tissue engineering a tendon-bone junction with biodegradable |
| C5 | Is it the stiffness or other cues of hydroxyapatite that drive osteogenic differentiation of periosteum-derived stem cells? | PMC4451686 | 1 | PMC4451686: Decoupling the role of stiffness from other hydroxyapatite s |
| C6 | How do chitosan-alginate hydrogels with ascorbic acid and tocopherol perform for skin wound healing under hypoxic versus normal oxygen conditions? | PMC10642036 | 1 | PMC10642036: Synergistic effect of chitosan-alginate composite hydrogel e |
| C7 | Does rapamycin delay replicative senescence equally in bone marrow mesenchymal stromal cells from different donors? | PMC6354956 | 1 | PMC6354956: Individual response to mTOR inhibition in delaying replicati |
| C8 | How does scaffold matrix stiffness steer stem cells towards different lineages, according to computational models? | PMC5615312 | 1 | PMC5615312: Design of Three-Dimensional Scaffolds with Tunable Matrix St |
