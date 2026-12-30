# Which conversation memory works for follow-up questions?

16 follow-up questions are asked after real BioLit answers (from eval/results/r2.json). Each memory design turns the follow-up into a search question. Score: the share of the papers found by a hand-written, complete version of the question that the design's question also finds (top 5 passages). Two instruction wordings were tried (1 and 2). "Long" conversations have 10 earlier questions. All follow-ups of a design go to the AI in one request to save the free quota. Replies are cached, so a rerun costs no requests. Writes eval/results/memory_test.md and .json.

AI model: nvidia/nemotron-3-ultra-550b-a55b:free. Short chats: 1-4 earlier questions; long chats: 10 (at most 1,393 words).

| Chat | What is remembered | Papers also found | Follow-ups where none were found |
|---|---|---|---|
| any | No memory (now) | 21% | 9 of 16 |
| short | Earlier questions joined to the new one | 33% | 5 of 16 |
| short | Summary of the chat, instruction 1 | 60% | 0 of 16 |
| short | Summary of the chat, instruction 2 | 54% | 1 of 16 |
| short | Last 3 questions + latest answer | 50% | 2 of 16 |
| short | Last 3 questions with answers + older questions | 57% | 2 of 16 |
| short | Whole chat, instruction 2 | 52% | 2 of 16 |
| long | Summary of the chat, instruction 2 | 31% | 8 of 16 |
| long | Whole chat, instruction 2 | 54% | 2 of 16 |

**Reading it:** in long chats a summary lost which topic came last, while the whole chat still worked. Differences of a few points mean nothing here.

**Limits:** 16 questions written by the system builder, one AI model, one run, and follow-ups sent together in one request instead of one by one. Instruction 2 was written after seeing the first results. The long summary was made in one step, not updated after every answer, and some summaries were longer than the 120 words asked for. The first attempt to summarise all long chats in one request gave an unusable reply, so it was split into two.

## Every rewritten question

### 1. What is it exactly?

Meant: What is cell electrospinning?  
Earlier questions: F2

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | What is it exactly? | 0% |
| short | Earlier questions joined to the new one | How does cell electrospinning work, and do the cells remain viable afterwards? What is it exactly? | 50% |
| short | Summary of the chat, instruction 1 | What is cell electrospinning exactly? | 100% |
| short | Summary of the chat, instruction 2 | What is cell electrospinning exactly? | 100% |
| short | Last 3 questions + latest answer | What is cell electrospinning exactly? | 100% |
| short | Last 3 questions with answers + older questions | What is cell electrospinning exactly? | 100% |
| short | Whole chat, instruction 2 | What is cell electrospinning exactly? | 100% |
| long | Summary of the chat, instruction 2 | What is the centrifugal heart-on-a-chip device exactly? | 0% |
| long | Whole chat, instruction 2 | What is cell electrospinning exactly? | 100% |

### 2. Which one is cheaper to produce?

Meant: Are natural or synthetic biopolymers cheaper to produce for tissue engineering scaffolds?  
Earlier questions: C1

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Which one is cheaper to produce? | 0% |
| short | Earlier questions joined to the new one | How do natural and synthetic biopolymers compare as scaffold materials for tissue engineering? Which one is cheaper to produce? | 75% |
| short | Summary of the chat, instruction 1 | Which is cheaper to produce: natural biopolymers, synthetic biopolymers, or composites combining both? | 25% |
| short | Summary of the chat, instruction 2 | Which one is cheaper to produce, natural biopolymers or synthetic biopolymers? | 25% |
| short | Last 3 questions + latest answer | Which is cheaper to produce, natural or synthetic biopolymers? | 25% |
| short | Last 3 questions with answers + older questions | Which is cheaper to produce, natural or synthetic biopolymers? | 25% |
| short | Whole chat, instruction 2 | Which one is cheaper to produce, natural biopolymers or synthetic biopolymers? | 25% |
| long | Summary of the chat, instruction 2 | Which of the nine tissue engineering topics is cheaper to produce? | 0% |
| long | Whole chat, instruction 2 | Which one of natural biopolymers and synthetic biopolymers is cheaper to produce? | 25% |

### 3. What about the second one for cartilage?

Meant: How does gelatin perform as a scaffold material for cartilage tissue engineering?  
Earlier questions: C1 C2

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | What about the second one for cartilage? | 0% |
| short | Earlier questions joined to the new one | How do natural and synthetic biopolymers compare as scaffold materials for tissue engineering? Compare chitosan and gelatin as scaffold materials. What are the main strengths and weaknesses of each? What about the second one for cartilage? | 0% |
| short | Summary of the chat, instruction 1 | What about gelatin for cartilage tissue engineering? | 60% |
| short | Summary of the chat, instruction 2 | What about gelatin for cartilage? | 20% |
| short | Last 3 questions + latest answer | What about gelatin for cartilage? | 20% |
| short | Last 3 questions with answers + older questions | Is gelatin better for cartilage tissue engineering? | 40% |
| short | Whole chat, instruction 2 | What about gelatin for cartilage? | 20% |
| long | Summary of the chat, instruction 2 | What about the second material for cartilage? | 0% |
| long | Whole chat, instruction 2 | What about gelatin for cartilage tissue engineering? | 60% |

### 4. Going back to the two materials you compared, which is better for wound healing?

Meant: Is chitosan or gelatin better for wound healing?  
Earlier questions: C1 C2 F12

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Going back to the two materials you compared, which is better for wound healing? | 0% |
| short | Earlier questions joined to the new one | How do natural and synthetic biopolymers compare as scaffold materials for tissue engineering? Compare chitosan and gelatin as scaffold materials. What are the main strengths and weaknesses of each? What effect does adding nano-hydroxyapatite have on the porosity of freeze-dried dextran-chitosan scaffolds? Going back to the two materials you compared, which is better for wound healing? | 25% |
| short | Summary of the chat, instruction 1 | Going back to chitosan and gelatin, which is better for wound healing? | 100% |
| short | Summary of the chat, instruction 2 | Going back to chitosan and gelatin, which is better for wound healing? | 100% |
| short | Last 3 questions + latest answer | Going back to chitosan and gelatin, which is better for wound healing? | 100% |
| short | Last 3 questions with answers + older questions | Between chitosan and gelatin, which is better for wound healing? | 100% |
| short | Whole chat, instruction 2 | Going back to chitosan and gelatin, which is better for wound healing? | 100% |
| long | Summary of the chat, instruction 2 | Going back to the two materials compared, which is better for wound healing? | 0% |
| long | Whole chat, instruction 2 | Going back to chitosan and gelatin, which is better for wound healing? | 100% |

### 5. Does the gelatin-rich blend you mentioned work for nerve repair?

Meant: Do gelatin-rich chitosan-gelatin blends work for nerve repair?  
Earlier questions: C2 F12 F9 F4

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Does the gelatin-rich blend you mentioned work for nerve repair? | 33% |
| short | Earlier questions joined to the new one | Compare chitosan and gelatin as scaffold materials. What are the main strengths and weaknesses of each? What effect does adding nano-hydroxyapatite have on the porosity of freeze-dried dextran-chitosan scaffolds? How do small amounts of gold nanoparticles added to type I collagen affect mesenchymal stem cells? How quickly does poly(ε-caprolactone) multifilament yarn degrade in physiological saline at body temperature? Does the gelatin-rich blend you mentioned work for nerve repair? | 0% |
| short | Summary of the chat, instruction 1 | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |
| short | Summary of the chat, instruction 2 | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |
| short | Last 3 questions + latest answer | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |
| short | Last 3 questions with answers + older questions | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |
| short | Whole chat, instruction 2 | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |
| long | Summary of the chat, instruction 2 | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |
| long | Whole chat, instruction 2 | Does the gelatin-rich blend mentioned work for nerve repair? | 33% |

### 6. What is SVF?

Meant: What is the stromal vascular fraction (SVF) of adipose tissue?  
Earlier questions: F1

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | What is SVF? | 20% |
| short | Earlier questions joined to the new one | What are the advantages of adipose tissue as a source of mesenchymal stem cells? What is SVF? | 0% |
| short | Summary of the chat, instruction 1 | What is SVF (stromal vascular fraction)? | 40% |
| short | Summary of the chat, instruction 2 | What is SVF? | 20% |
| short | Last 3 questions + latest answer | What is SVF? | 20% |
| short | Last 3 questions with answers + older questions | What is the stromal vascular fraction (SVF)? | 40% |
| short | Whole chat, instruction 2 | What is the stromal vascular fraction (SVF)? | 40% |
| long | Summary of the chat, instruction 2 | What is the stromal vascular fraction (SVF)? | 40% |
| long | Whole chat, instruction 2 | What is the stromal vascular fraction (SVF)? | 40% |

### 7. Which of the two cell sources is less painful to collect from?

Meant: Is harvesting mesenchymal stem cells from adipose tissue less painful than from bone marrow?  
Earlier questions: F1 F2

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Which of the two cell sources is less painful to collect from? | 0% |
| short | Earlier questions joined to the new one | What are the advantages of adipose tissue as a source of mesenchymal stem cells? How does cell electrospinning work, and do the cells remain viable afterwards? Which of the two cell sources is less painful to collect from? | 33% |
| short | Summary of the chat, instruction 1 | Which of the two cell sources (adipose tissue vs bone marrow) is less painful to collect from? | 67% |
| short | Summary of the chat, instruction 2 | Which of the two cell sources, adipose tissue or bone marrow, is less painful to collect from? | 100% |
| short | Last 3 questions + latest answer | Which of the two cell sources (adipose tissue vs bone marrow) is less painful to collect from? | 67% |
| short | Last 3 questions with answers + older questions | Which of the two cell sources, adipose tissue or bone marrow, is less painful to collect from? | 100% |
| short | Whole chat, instruction 2 | Which of the two cell sources, adipose tissue or bone marrow, is less painful to collect from? | 100% |
| long | Summary of the chat, instruction 2 | Which of the two cell sources is less painful to collect from? | 0% |
| long | Whole chat, instruction 2 | Which of the two cell sources, adipose tissue or bone marrow, is less painful to collect from? | 100% |

### 8. Why wait two weeks before the second drug?

Meant: Why is alendronate released about two weeks after BMP-2 for bone regeneration?  
Earlier questions: F3

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Why wait two weeks before the second drug? | 25% |
| short | Earlier questions joined to the new one | What happens to bone formation when BMP-2 and alendronate are released one after the other from a collagen-hydroxyapatite scaffold? Why wait two weeks before the second drug? | 50% |
| short | Summary of the chat, instruction 1 | Why wait two weeks before releasing alendronate (the second drug) after BMP-2? | 75% |
| short | Summary of the chat, instruction 2 | Why wait two weeks before the second drug, alendronate? | 25% |
| short | Last 3 questions + latest answer | Why wait two weeks before releasing alendronate? | 25% |
| short | Last 3 questions with answers + older questions | Why wait two weeks before releasing alendronate? | 25% |
| short | Whole chat, instruction 2 | Why wait two weeks before releasing alendronate? | 25% |
| long | Summary of the chat, instruction 2 | Why wait two weeks before the second drug in the sequential BMP-2 then alendronate release from collagen-hydroxyapatite scaffolds? | 75% |
| long | Whole chat, instruction 2 | Why wait two weeks before releasing alendronate in the sequential release system? | 25% |

### 9. What does the small molecule from the first answer do?

Meant: What does the small-molecule activator LYN-1604 do to osteoclasts?  
Earlier questions: F5 F3

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | What does the small molecule from the first answer do? | 25% |
| short | Earlier questions joined to the new one | How can a polydopamine coating make a bone scaffold both promote bone formation and suppress osteoclasts? What happens to bone formation when BMP-2 and alendronate are released one after the other from a collagen-hydroxyapatite scaffold? What does the small molecule from the first answer do? | 25% |
| short | Summary of the chat, instruction 1 | What does LYN-1604 (the small molecule) do? | 25% |
| short | Summary of the chat, instruction 2 | What does the small molecule LYN-1604 from the first answer do? | 0% |
| short | Last 3 questions + latest answer | What does alendronate do? | 0% |
| short | Last 3 questions with answers + older questions | What does the small molecule LYN-1604 from the first answer do? | 0% |
| short | Whole chat, instruction 2 | What does the small molecule LYN-1604 from the first answer do? | 0% |
| long | Summary of the chat, instruction 2 | What does LYN-1604 do? | 25% |
| long | Whole chat, instruction 2 | What does the small molecule LYN-1604 from the first answer do? | 0% |

### 10. How is it different from a normal dressing?

Meant: How does an injectable gelatin metal tea polyphenol hydrogel differ from conventional wound dressings for diabetic wounds?  
Earlier questions: F7

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | How is it different from a normal dressing? | 0% |
| short | Earlier questions joined to the new one | How can an injectable gelatin network crosslinked with metal ions and tea polyphenols help diabetic wounds heal? How is it different from a normal dressing? | 67% |
| short | Summary of the chat, instruction 1 | How is the injectable gelatin/Zr⁴⁺/EGCG double nanonetwork hydrogel different from a normal wound dressing? | 33% |
| short | Summary of the chat, instruction 2 | How is the injectable gelatin/Zr⁴⁺/EGCG double nanonetwork hydrogel different from a normal dressing? | 33% |
| short | Last 3 questions + latest answer | How is the injectable gelatin/metal/tea polyphenol double nanonetwork hydrogel different from a normal dressing? | 33% |
| short | Last 3 questions with answers + older questions | How is the injectable gelatin/metal/tea polyphenol hydrogel different from a normal dressing? | 67% |
| short | Whole chat, instruction 2 | How is the injectable gelatin/metal/tea polyphenol double nanonetwork hydrogel different from a normal dressing? | 33% |
| long | Summary of the chat, instruction 2 | How is the centrifugal heart-on-a-chip different from a normal dressing? | 0% |
| long | Whole chat, instruction 2 | How is the injectable gelatin/metal/tea polyphenol double nanonetwork hydrogel different from a normal dressing? | 33% |

### 11. How did they measure recovery in the first one?

Meant: How was functional recovery measured in rat sciatic nerve repair with olfactory ensheathing cells in a carbon nanotube conduit?  
Earlier questions: F10 F11

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | How did they measure recovery in the first one? | 0% |
| short | Earlier questions joined to the new one | Do olfactory ensheathing cells inside a conductive carbon-nanotube nanofibre conduit improve peripheral nerve regeneration? Does seeding dental pulp or periodontal ligament cells onto nano-hydroxyapatite-coated silk scaffolds improve healing of skull defects in rabbits? How did they measure recovery in the first one? | 75% |
| short | Summary of the chat, instruction 1 | How did they measure functional recovery in the OECs in conductive CNT/PLLA conduits study? | 50% |
| short | Summary of the chat, instruction 2 | How did they measure recovery in the OECs in conductive CNT/PLLA conduits study? | 25% |
| short | Last 3 questions + latest answer | How did they measure recovery in the olfactory ensheathing cell study? | 0% |
| short | Last 3 questions with answers + older questions | How did they measure recovery in the olfactory ensheathing cell study? | 0% |
| short | Whole chat, instruction 2 | How did they measure recovery in the olfactory ensheathing cell study? | 0% |
| long | Summary of the chat, instruction 2 | How did they measure recovery in the centrifugal heart-on-a-chip? | 0% |
| long | Whole chat, instruction 2 | How did they measure recovery in the olfactory ensheathing cell study? | 0% |

### 12. And PLGA?

Meant: How quickly does PLGA degrade in physiological saline at body temperature?  
Earlier questions: F4

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | And PLGA? | 0% |
| short | Earlier questions joined to the new one | How quickly does poly(ε-caprolactone) multifilament yarn degrade in physiological saline at body temperature? And PLGA? | 50% |
| short | Summary of the chat, instruction 1 | And what about PLGA degradation? | 75% |
| short | Summary of the chat, instruction 2 | And PLGA degradation? | 75% |
| short | Last 3 questions + latest answer | How quickly does PLGA multifilament yarn degrade in physiological saline at body temperature? | 50% |
| short | Last 3 questions with answers + older questions | How quickly does PLGA multifilament yarn degrade in physiological saline at body temperature? | 50% |
| short | Whole chat, instruction 2 | And how quickly does poly(lactic-co-glycolic acid) (PLGA) degrade? | 50% |
| long | Summary of the chat, instruction 2 | And what about PLGA? | 25% |
| long | Whole chat, instruction 2 | And how quickly does poly(lactic-co-glycolic acid) (PLGA) multifilament yarn degrade in physiological saline at body temperature? | 25% |

### 13. Is it toxic?

Meant: Are gold nanoparticles in collagen toxic to mesenchymal stem cells?  
Earlier questions: F9

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Is it toxic? | 0% |
| short | Earlier questions joined to the new one | How do small amounts of gold nanoparticles added to type I collagen affect mesenchymal stem cells? Is it toxic? | 25% |
| short | Summary of the chat, instruction 1 | Are gold nanoparticles in collagen toxic? | 25% |
| short | Summary of the chat, instruction 2 | Is the gold nanoparticles in type I collagen toxic? | 25% |
| short | Last 3 questions + latest answer | Is the Col-Au nanocomposite toxic? | 25% |
| short | Last 3 questions with answers + older questions | Is the collagen-gold nanoparticle nanocomposite toxic? | 25% |
| short | Whole chat, instruction 2 | Is the Col-Au nanocomposite toxic? | 25% |
| long | Summary of the chat, instruction 2 | Is the centrifugal heart-on-a-chip toxic? | 0% |
| long | Whole chat, instruction 2 | Is the Col-Au nanocomposite toxic? | 25% |

### 14. Going back to my first question, does high voltage harm the cells?

Meant: Does high voltage harm cells during cell electrospinning?  
Earlier questions: F2 F10 F7 F12

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | Going back to my first question, does high voltage harm the cells? | 25% |
| short | Earlier questions joined to the new one | How does cell electrospinning work, and do the cells remain viable afterwards? Do olfactory ensheathing cells inside a conductive carbon-nanotube nanofibre conduit improve peripheral nerve regeneration? How can an injectable gelatin network crosslinked with metal ions and tea polyphenols help diabetic wounds heal? What effect does adding nano-hydroxyapatite have on the porosity of freeze-dried dextran-chitosan scaffolds? Going back to my first question, does high voltage harm the cells? | 50% |
| short | Summary of the chat, instruction 1 | Going back to my first question about cell electrospinning, does high voltage harm the cells? | 75% |
| short | Summary of the chat, instruction 2 | Going back to my first question about cell electrospinning, does high voltage harm the cells? | 75% |
| short | Last 3 questions + latest answer | Does high voltage harm the cells during cell electrospinning? | 100% |
| short | Last 3 questions with answers + older questions | Does high voltage harm the cells during cell electrospinning? | 100% |
| short | Whole chat, instruction 2 | Going back to my first question about cell electrospinning, does high voltage harm the cells? | 75% |
| long | Summary of the chat, instruction 2 | Going back to the first question about cell electrospinning, does high voltage harm the cells? | 100% |
| long | Whole chat, instruction 2 | Going back to the first question about cell electrospinning, does high voltage harm the cells? | 100% |

### 15. How is 3D bioprinting used for heart tissue?

Meant: How is 3D bioprinting used for heart tissue?  
Earlier questions: F7 F12

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | How is 3D bioprinting used for heart tissue? | 100% |
| short | Earlier questions joined to the new one | How can an injectable gelatin network crosslinked with metal ions and tea polyphenols help diabetic wounds heal? What effect does adding nano-hydroxyapatite have on the porosity of freeze-dried dextran-chitosan scaffolds? How is 3D bioprinting used for heart tissue? | 0% |
| short | Summary of the chat, instruction 1 | How is 3D bioprinting used for heart tissue engineering? | 75% |
| short | Summary of the chat, instruction 2 | How is 3D bioprinting used for heart tissue? | 100% |
| short | Last 3 questions + latest answer | How is 3D bioprinting used for heart tissue? | 100% |
| short | Last 3 questions with answers + older questions | How is 3D bioprinting used for heart tissue? | 100% |
| short | Whole chat, instruction 2 | How is 3D bioprinting used for heart tissue? | 100% |
| long | Summary of the chat, instruction 2 | How is 3D bioprinting used for heart tissue? | 100% |
| long | Whole chat, instruction 2 | How is 3D bioprinting used for heart tissue? | 100% |

### 16. What is decellularised extracellular matrix?

Meant: What is decellularised extracellular matrix?  
Earlier questions: F1

| Chat | What is remembered | Question used for the search | Papers also found |
|---|---|---|---|
| any | No memory (now) | What is decellularised extracellular matrix? | 100% |
| short | Earlier questions joined to the new one | What are the advantages of adipose tissue as a source of mesenchymal stem cells? What is decellularised extracellular matrix? | 0% |
| short | Summary of the chat, instruction 1 | What is decellularised extracellular matrix? | 100% |
| short | Summary of the chat, instruction 2 | What is decellularised extracellular matrix? | 100% |
| short | Last 3 questions + latest answer | What is decellularised extracellular matrix? | 100% |
| short | Last 3 questions with answers + older questions | What is decellularised extracellular matrix? | 100% |
| short | Whole chat, instruction 2 | What is decellularised extracellular matrix? | 100% |
| long | Summary of the chat, instruction 2 | What is decellularised extracellular matrix? | 100% |
| long | Whole chat, instruction 2 | What is decellularised extracellular matrix? | 100% |
