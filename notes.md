# Extraction analysis: 10050-medicare-and-you.pdf

Pages analyzed: 128.
Snippets are copied from the JSON; `\n` marks a line break. Each snippet is limited to about 200 characters.

## Low-text pages

The JSON flags 4 page(s); the recorded threshold is 100 non-whitespace characters.
- Page 60 (12 non-whitespace characters): `60\nNotes\nNotes\n`
- Page 100 (8 non-whitespace characters): `100\nNotes\n`
- Page 118 (8 non-whitespace characters): `118\nNotes\n`
- Page 127 (0 non-whitespace characters): *(no extracted text)*

## Odd characters

Counts are occurrences in extracted text. Presence alone does not mean the character is an extraction error.
- ligature ff (U+FB00 LATIN SMALL LIGATURE FF): 0.
- ligature fi (U+FB01 LATIN SMALL LIGATURE FI): 0.
- ligature fl (U+FB02 LATIN SMALL LIGATURE FL): 0.
- ligature ffi (U+FB03 LATIN SMALL LIGATURE FFI): 0.
- ligature ffl (U+FB04 LATIN SMALL LIGATURE FFL): 0.
- ligature st (U+FB05 LATIN SMALL LIGATURE LONG S T): 0.
- ligature st (alternate) (U+FB06 LATIN SMALL LIGATURE ST): 0.
- non-breaking space (U+00A0 NO-BREAK SPACE): 29 occurrence(s), on page(s) 4, 5, 6, 7, 8. Example, page 4: ` \n(CPAP) devices & accessories 40\nCosmetic surgery 58\nCost Plan. Go to Medicare Cost Plans.\nCost Savings. Go to Medicare Savings \nPrograms.\nCosts (copayments, coinsurance, \ndeductibles, and...`
- narrow non-breaking space (U+202F NARROW NO-BREAK SPACE): 0.
- figure space (U+2007 FIGURE SPACE): 0.
- bullet (U+2022 BULLET): 385 occurrence(s), on page(s) 9, 10, 13, 14, 17, 19, 20, 22, 24, 28, 29, 30, 31, 33, 36, 38, 39, 42, 45, 46, 47, 49, 52, 56, 58, 59, 62, 63, 64, 65, 66, 67, 69, 70, 71, 72, 73, 74, 75, 77, 78, 79, 81, 82, 83, 84, 85, 90, 91, 96, 97, 98, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 120, 121. Example, page 9: `are the parts of \nMedicare?\nPart A – Hospital Insurance \nHelps cover:\n• Inpatient care in hospitals\n• Skilled nursing facility care\n• Hospice care\n• Home health care\nGo to pages 27–32. \nPa...`
- black small square (U+25AA BLACK SMALL SQUARE): 0.
- white small square (U+25AB WHITE SMALL SQUARE): 0.
- white bullet (U+25E6 WHITE BULLET): 0.
- black circle (U+25CF BLACK CIRCLE): 0.
- black diamond (U+25C6 BLACK DIAMOND): 0.
- triangular bullet (U+2023 TRIANGULAR BULLET): 0.
- black square (U+25A0 BLACK SQUARE): 0.
- replacement character (U+FFFD REPLACEMENT CHARACTER): 0.

## Page-length outliers

Lengths count extracted Python characters, including whitespace; these are the exact minimum and maximum, not a statistical outlier test.
- Shortest: page 127, 0 characters. Example: *(no extracted text)*
- Longest: page 89, 3420 characters. Example: `Section 6: Medicare drug coverage (Part D)\n89\n2026\nIn 2026, Medicare recalculated Mrs. Martinez’s penalty using the 2026 base \nben`

## Needs human verification against the PDF

The following are candidates based on text-only heuristics. The JSON cannot establish visual layout, intended hyphens, or whether low text is caused by a scan.

### Possible scanned pages

The low-text flags are confirmed in the JSON, but these pages are not confirmed to be scanned: 60, 100, 118, 127.

### Repeated headers or footers

Exact non-empty lines occurring on more than 20% of pages (counted once per page):
- 32/128 pages: `Section 2: Find out what Medicare covers` Pages: 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59.
The repeated-line counts are confirmed by the JSON; whether these lines are running headers/footers needs visual review.

### Table-like or jumbled content

Heuristic: at least 15 non-empty lines of 20 characters or fewer, or at least 5 numeric/currency/percentage-only lines.
- Page 4 (28 short lines, 10 numeric-like lines). Example: `Creditable prescription drug coverage 68, \n83, 85, 87–89, 93, 97, 119\nD`
- Page 5 (33 short lines, 6 numeric-like lines). Example: `Home health care/services 9, 28, 32, 46, \n104\nHome infusion therapy services, equipment `
- Page 6 (28 short lines, 10 numeric-like lines). Example: `Medicare Summary Notice (MSN) 62–63, \n95, 103, 105, 109\nMedicare Supplement Insurance `
- Page 7 (25 short lines, 7 numeric-like lines). Example: `Railroad Retirement Board (RRB) 15–16, 20, \n24, 27, 62, 86, 113\nReferral 122`
- Page 8 (26 short lines, 6 numeric-like lines). Example: `“Welcome to Medicare” preventive visit 43, \n57\nWellness visit 9, 38, 57–58`
- Page 10 (23 short lines). Example: `10\nYour Medicare options`
- Page 21 (23 short lines). Example: `Section 1: How Medicare works\n21\nHow does my other insurance work with Medicare?`
- Page 61 (17 short lines). Example: `61\nNeed definitions? Words in blue are defined on pages 119–122.`
- Page 74 (16 short lines). Example: `Section 4: Medicare Advantage Plans & other options\n74\nIf you have Medicare and get full Medicaid benefits, you may be able to joi`
- Page 75 (17 short lines). Example: `Section 4: Medicare Advantage Plans & other options\n75\nOpen `
- Page 76 (21 short lines). Example: `Section 4: Medicare Advantage Plans & other options\n76\nSpecial `
- Page 80 (70 short lines, 37 numeric-like lines). Example: `hospital costs\n100% 100% 100% 100% 100% 100%\n100%`
- Page 114 (35 short lines, 12 numeric-like lines). Example: `Program (SHIP) \n1-800-243-5463\nAlaska`
- Page 115 (40 short lines, 15 numeric-like lines). Example: `Advisors (SHIBA) \n1-800-247-4422\nIllinois`
- Page 116 (46 short lines, 16 numeric-like lines). Example: `Assistance Program (SHIP) \n1-800-551-3191\nNebraska`
- Page 117 (35 short lines, 13 numeric-like lines). Example: `Aging \n1-800-868-9095\nSouth Dakota`
These signals can also come from indexes, headings, contact lists, or legitimate tables; they are not confirmed extraction defects.

### Hyphenation and line-break damage

Candidate words with a hyphen immediately before a line break and letters on the next line:
- Page 4: `l health integration services 35, \n91\nBeneficiary and Family Centered Care-\nQuality Improvement Organization 104, \n112\nBenefit period 30–31, 119\nBenefits Coordination 22, 112\nBills 24–25, 62...`
- Page 14: `• Learn about your Medicare premiums. Visit Medicare.gov/basics/costs/pay-\npremiums.\nNew!\nMedicare.gov/plan-compare\n`
- Page 24: `ou’ll get a monthly bill (pages 24 and 86). Go to Medicare.gov/basics/forms-\npublications-mailings/mailings/costs-and-coverage/medicare-premium-bill.\nThere are 4 ways to pay your premium bill: \n...`
- Page 24: `from \nyour savings or checking account each month. Visit Medicare.gov/medicare-\neasy-pay, or call 1-800-MEDICARE (1-800-633-4227) to find out how to sign up. \nTTY users can call 1-877-486-2048.\...`
- Page 25: `miums.\nIf you need to change your address on your bill, visit SSA.gov/personal-\nrecord/update-contact-information.\nImportant! If you get a notice from Social Security about retroactive \nbenefit...`
- Page 26: `lity.\nTo learn more about ACOs, visit Medicare.gov/providers-services/coordinating-\ncare or call 1-800-MEDICARE.\nNew!\n`
- Page 27: `fices, \nand other health care facilities. You may be eligible for the Medicare-\ncovered services in this section if you have both Part A and Part B.\nIf you have Original Medicare, you’ll use you...`
- Page 43: `ysician assistants, physical therapists, occupational therapists, and speech-\nlanguage pathologists. If you’re getting mental health care services, you can \nget these services from licensed clini...`
- Page 48: ` \nsupplier. These suppliers may be traditional health care providers, virtual-\nonly providers, or organizations like community centers or faith-based \norganizations. To find a supplier or learn...`
- Page 51: `because \nthey’re preventive services. Visit Medicare.gov/coverage/pre-exposure-\nprophylaxis-prep-for-hiv-prevention to learn more about PrEP and related \nservices.\nNote: If you have HIV and tak...`
- Page 52: `he care and providers you need. Visit Medicare.gov/coverage/principal-illness-\nnavigation-services to learn more. \nPreventive service  \nProstate cancer screenings \nMedicare covers digital recta...`
- Page 55: `There are some limited exceptions. Visit Medicare.gov/coverage/travel-outside-\nthe-u.s. to learn more. \nMedicare may cover medically necessary ambulance transportation to a foreign \nhospital onl...`
- Page 61: `h care \nprovider, or hospital? \nIn most cases, yes. You can go to any Medicare-\nenrolled doctor, other health care provider, hospital, \nor other facility that accepts Medicare patients \nanywhe...`
- Page 61: `at accepts Medicare patients \nanywhere in the U.S. Visit Medicare.gov/care-\ncompare to find and compare providers, hospitals, \nand facilities in your area.\nDoes it cover \nprescription drugs? \...`
- Page 78: `: \n• Medicare.gov/providers-services/claims-appeals-complaints/claims/share-\nyour-medicare-claims \n• Medicare.gov/providers-services/claims-appeals-complaints/claims/share-\nyour-medicare-claims...`
- Page 78: `s \n• Medicare.gov/providers-services/claims-appeals-complaints/claims/share-\nyour-medicare-claims/connected-apps\n Go to pages 10–12 for an overview of your Medicare options.\nNew!\n`
- Page 93: `about how Medicare and COBRA work together, visit Medicare.gov/basics/get-\nstarted-with-medicare/medicare-basics/working-past-65/cobra-coverage. You \ncan also call the Benefits Coordination & Rec...`
- Page 95: `e \nworking, and you lost your Social Security disability benefits and premium-\nfree Part A because you returned to work.\nIf you sign up for the immunosuppressive drug benefit (page 55) and have...`
- Page 103: `n sends you, call your plan, or visit Medicare.gov/providers-services/claims-\nappeals-complaints/appeals/medicare-health-plans. \nIf you have a separate Medicare drug plan \nEven before you buy a...`
- Page 104: `. \nFor more information, visit Medicare.gov/providers-services/claims-appeals-\ncomplaints/appeals/drug-plans.\nHow do I ask for a coverage determination or exception? \nYou or your prescriber mus...`
- Page 110: `8. \nVisit Medicare.gov/basics/your-medicare-rights/get-help-with-your-rights-\nprotections to learn more. \n`
- Page 112: `can call 1-877-486-2048. Visit Medicare.gov/providers-services/claims-appeals-\ncomplaints/complaints for more information.\n`
These may be line-wrap splits or intentional hyphenated terms; the PDF is needed to tell.

### Possible reading-order problems

Heuristic: pages with at least three standalone capital-letter labels that move backward alphabetically, which can indicate interleaved columns.
- Page 4 (labels D -> A -> B -> C). Example: `Index of topics\nA\nAbdominal aortic aneurysm screenings 33\nAccessible Communications 124`
- Page 5 (labels G -> H -> I -> J -> E -> F). Example: `43, 46, 47, 92\nE\nEKG/ECG 43, 54\nElectronic handbook 67`
- Page 6 (labels N -> O -> K -> L -> M). Example: `Oxygen 43\nK\nKidney disease education 47\nKidney (renal) dialysis. Go to Dialysis. `
- Page 7 (labels R -> S -> P). Example: `Part D (Medicare drug plans) 84, 93, 97\nP\nPACE. Go to Program of All-inclusive Care \nfor the Elderly.`
- Page 8 (labels U -> V -> W -> X -> T). Example: `Surgical dressing services 53\nT\nTax forms 23\nTelehealth 25, 53`
This text-only clue does not prove a reading-order error or identify all sidebars; compare these pages with the PDF.
