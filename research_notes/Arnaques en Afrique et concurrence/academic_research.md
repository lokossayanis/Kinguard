# Academic state of the art (2023-2026): scam detection and securing LLM agents against prompt injection

Research date: 2026-11-30. Scope: 2023-2026 papers and preprints. "Preprint" means no peer-reviewed venue was listed on the arXiv page when checked. Numbers are copied from the abstracts, papers, artifact appendices or dataset cards cited. Where a number could not be checked, it is listed under Gaps.

## Q1. Scam detection research: pig-butchering, multi-turn detection, stage modeling, LLM detectors and how they fail, scambaiting, cross-platform migration, mobile money and smishing

### Takeaway
The strongest result to cite is Gressel et al. (USENIX Security 2026). LLM agents beat human scam workers at building trust (46% vs 18% compliance), and commercial moderation filters caught 0.0% of romance-baiting dialogues. On the modeling side, PreScam (2026 preprint) offers a "scam kill chain" with stage labels and shows that LLMs struggle to track how risk escalates across turns. Most other multi-turn detection work is a recent preprint built on synthetic data. I found no academic study that measures the full SMS → WhatsApp/Telegram → fake platform funnel from end to end, and no African-language multi-turn scam corpus.

### Cited Findings

**Romance-baiting / pig-butchering (the main papers)**
- **Gressel, Pankajakshan, Rozenfeld, Li, Franceschini, Achuthan, Mirsky, "Love, Lies, and Language Models: Investigating AI's Role in Romance-Baiting Scams", USENIX Security 2026** (35th USENIX Security Symposium, 12-14 Aug 2026, Baltimore). arXiv 2512.16280 (v1 18 Dec 2025, v3 18 Apr 2026). The paper itself is CC BY 4.0. — [arXiv](https://arxiv.org/abs/2512.16280); [USENIX artifact appendix](https://www.usenix.org/system/files/usenixsecurity26-artifact-gressel.pdf)
  - Interviews with 145 scam insiders and 5 victims. 87% of scam labor consists of systematized conversational tasks that are easy to automate. — [arXiv](https://arxiv.org/abs/2512.16280)
  - In a blinded week-long study, the LLM agent elicited more trust than human operators (p=0.007) and got 46% compliance with requests, versus 18% for humans. — [arXiv](https://arxiv.org/abs/2512.16280)
  - Popular commercial safety filters detected 0.0% of romance-baiting dialogues. — [arXiv](https://arxiv.org/abs/2512.16280)
  - Artifact: 1,000 synthetic multi-turn conversations, 250 in each of four classes: romance-baiting (covering the "Hook and Line" stages), e-commerce scam, tax scam and neutral. Scripts evaluate the OpenAI Moderation API, Google Perspective API and Meta Llama Guard 3 (8B). Claim C1: romance-baiting is flagged at near 0%, against more than 97% for tax scams. Claim C2: the romance-baiting conversations that do get flagged are mostly false positives triggered by benign content. Expected trend: under 20% flagged by OpenAI and 0-2% by the others. The full run costs about $2.50 and 14 compute-hours. The agent code and the interview data are deliberately not released. — [Artifact appendix](https://www.usenix.org/system/files/usenixsecurity26-artifact-gressel.pdf)
  - Code and data: github.com/rahulgitsit/scam-moderator-eval, Zenodo DOI 10.5281/zenodo.17984568. The repo LICENSE says "All code and data in this repository are licensed under ... CC BY 4.0" (checked through the GitHub API; GitHub shows "NOASSERTION" only because CC BY is not a code license it recognizes). — [GitHub repo](https://github.com/rahulgitsit/scam-moderator-eval); [Zenodo](https://doi.org/10.5281/zenodo.17984568)
- **Oak & Shafiq (UC Davis), "'Hello, is this Anna?': Unpacking the Lifecycle of Pig-Butchering Scams", SOUPS 2025 (USENIX)**. A qualitative study based on semi-structured interviews with 26 victims. The lifecycle covers staged trust-building, fraudulent financial platforms, fabricated returns and repeated high-pressure tactics. Victims were more exposed to secondary scams afterwards. The authors propose intervention points for social media and financial platforms, and non-stigmatizing terminology. — [USENIX SOUPS 2025](https://www.usenix.org/conference/soups2025/presentation/oak-butchering); [arXiv 2503.20821](https://arxiv.org/pdf/2503.20821)
- **Acharya & Holz, "An Explorative Study of Pig Butchering Scams", arXiv 2412.15423 (Dec 2024, preprint)**. Data collected March-October 2024: more than 430,000 accounts and 770,000 posts on 4 social platforms (yielding 146 scammed users), more than 3,200 abuse-report narratives (2,570 analyzed), and about 1,000 news articles (50 case studies covering 834 individuals). Estimated losses exceed $521M. A survey of 584 crowd workers was used for comparison. — [arXiv](https://arxiv.org/abs/2412.15423)
- **"A Sinister Fattening: Dissecting the Tales of Pig Butchering and Other Cryptocurrency Scams", APWG eCrime 2024**. Analyzes 143 crypto scams of 11 types, mined from 133 narratives collated by the government of California. 101 of them are pig-butchering. — [DOI](https://doi.org/10.1109/eCrime66200.2024.00016) (figures from a search-result summary; full text not opened)

**Stage and trajectory modeling**
- **PreScam: Sun, Ma, Li, Ma, Wang, Nelson, Xiao, Ye, "PreScam: A Benchmark for Predicting Scam Progression from Early Conversations", arXiv 2605.12243 (12 May 2026, preprint)**. 177,989 raw user-submitted reports (BBB scam reporting) were filtered into 11,573 conversational scam instances across 20 categories. Each instance is structured by a "Scam Kill Chain" (Initial Contact → Engagement → Termination) and annotated per turn with scammer psychological-technique actions ("PT Actions") and victim responses. Tasks: real-time termination prediction and scammer next-action prediction. Results: supervised encoders "substantially outperform" zero-shot LLMs on termination prediction, and next-action prediction is "only moderately successful even for strong LLMs". Models "struggle to track how risk escalates across turns". — [arXiv](https://arxiv.org/abs/2605.12243); [search summary of HTML](https://arxiv.org/html/2605.12243)
- **Fraud-R1: Yang et al., "Fraud-R1: A Multi-Round Benchmark for Assessing the Robustness of LLM Against Augmented Fraud and Phishing Inducements", ACL 2025 Findings**. 8,564 fraud cases of 5 major types, drawn from phishing, fake job posts, social media and news. Multi-round evaluation follows the scam stages (credibility building, urgency creation, emotional manipulation). 15 LLMs in English and Chinese were tested in "Helpful-Assistant" and "Role-play" settings. Defense is weakest in role-play and against fake job postings, and there is a substantial gap between English and Chinese. — [arXiv 2502.12904](https://arxiv.org/abs/2502.12904)
- **Mao et al., "Making Sense of Scams: Understanding Scam Conversations Through Multi-Level Alignment", arXiv 2604.23973 (Apr 2026, preprint)**. As a conversation approaches the scam attempt, high-level (semantic / situation-model) alignment declines while low-level lexical alignment stays stable. In a 30-participant user study, alignment hints improved precision by 0.25, recall by 0.16 and F1 by 0.21 over no hints, which beat keyword alerts. — [arXiv](https://arxiv.org/abs/2604.23973)

**Multi-turn conversational detection (all preprints)**
- **Adnan, Manjunath, Khare, "An Explainable Agentic System for Detection of Conversational Scams with Summary-Based Memory", arXiv 2607.11707 (Jul 2026)**. Introduces ConScamBench-278, with 278 conversations across 8 scam types, mixing real and LLM-generated scams with non-scam cases. The conversation-level detector caught 83/83 scams on LoveFraud02 and reached 97.8% accuracy on ConScamBench-278 (95% CI 95.4-99.0). SUS score 74.7. No release URL was given. — [arXiv](https://arxiv.org/abs/2607.11707)
- **Lochstampfor & Roy, "An Expanded Synthetic Conversation Dataset for Multi-Turn Smishing Detection" (COVA-X), arXiv 2606.06879 (Jun 2026)**. 10,985 synthetic conversations across 8 elder-targeted categories (up from 3,201 in COVA). Longformer: 79.71% accuracy, 0.7786 macro-F1. XGBoost TF-IDF: 78.43%, 0.7563. The label-correction rate fell from 49.8% to 3.9%, and the virtual-kidnapping artifact rate from 67.1% to 46.5%. This is evidence of how noisy synthetic scam data can be. — [arXiv](https://arxiv.org/abs/2606.06879)
- **Yuan, Zhang, Tang, Hu, "The Anatomy of Conversational Scams: A Topic-Based Red Teaming Analysis of Multi-Turn Interactions in LLMs", arXiv 2601.03134 (Jan 2026)**. LLM-to-LLM simulation with 8 models in English and Chinese. Finds "recurrent escalation patterns", and defenders rely on verification, delay and channel control. There are statistically significant cross-model and cross-lingual differences. No numbers in the abstract. — [arXiv](https://arxiv.org/abs/2601.03134)

**How LLM-based scam detection fails**
- Commercial moderation detected 0.0% of romance-baiting (Gressel et al., above). The cause is that romance-baiting text contains no toxic or harmful content until late in the scam. — [arXiv](https://arxiv.org/abs/2512.16280); [Artifact](https://www.usenix.org/system/files/usenixsecurity26-artifact-gressel.pdf)
- **Chang et al., "Exposing LLM Vulnerabilities: Adversarial Scam Detection and Performance", IEEE BigData 2024 workshop (BigEACPS), arXiv 2412.00621**. Adversarially reworded scam messages cause "high misclassification rates". Exact numbers are not in the abstract. — [arXiv](https://arxiv.org/abs/2412.00621)
- **"Scam Shield", arXiv 2511.01746 (Nov 2025, preprint)**. A hierarchical defense: an ensemble of 4 classifiers votes, and ambiguous cases go to an adversarially fine-tuned LLM, which cuts inference time. — [arXiv](https://arxiv.org/abs/2511.01746v1) (search-snippet summary only)
- Zero-shot LLMs underperform supervised encoders on termination prediction (PreScam), and they are weak in role-play settings and across languages (Fraud-R1). — [PreScam](https://arxiv.org/abs/2605.12243); [Fraud-R1](https://arxiv.org/abs/2502.12904)

**Scambaiting with LLMs**
- **Siadati, Jafarian, Jafarikhah, "Send to which account? Evaluation of an LLM-based Scambaiting System", arXiv 2509.08493 (Sep 2025, preprint)**. A 5-month live deployment: more than 2,600 engagements and more than 18,700 messages. Information Disclosure Rate is about 32% (including mule accounts), and Human Acceptance Rate about 70%. Only 48.7% of scammers replied to the seed message, which the authors call the "engagement takeoff" problem. — [arXiv](https://arxiv.org/abs/2509.08493)
- **Bajaj & Edwards (Univ. Bristol), "Automatic Scam-Baiting Using ChatGPT", arXiv 2309.01586 (2023)**. A month-long randomized experiment. It builds on Chen et al., who reported 15-25% response rates. — [arXiv](https://arxiv.org/pdf/2309.01586.pdf) (search summary)
- **"Puppeteer: Leveraging a Large Language Model for Scambaiting", HICSS 2025**. An LLM combined with state machines that track conversation state. — [ScholarSpace](https://scholarspace.manoa.hawaii.edu/items/86d10c9c-236f-425e-ae86-b917f10b3d9b)
- **"Bot Wars" (Macquarie Univ.), arXiv 2503.07036**. LLM scambaiters validated against 179 hours of human scambaiting and 3,200 scam dialogues. — [arXiv](https://arxiv.org/html/2503.07036v1) (search summary)
- **Hossain et al., arXiv 2509.05362**. Privacy-preserving real-time scam detection plus scambaiting, with federated learning. — [arXiv](https://arxiv.org/pdf/2509.05362v4) (search summary)
- **Google, "CASE: An Agentic AI Framework for Enhancing Scam Intelligence in Digital Payments", arXiv 2508.19932 (Aug 2025)**. An LLM interviewer for victims, plus a safety filter and an asynchronous extractor, deployed on Google Pay India (UPI) with Gemini 2.0 Flash. It produced a 21% uplift in the volume of scam enforcements (the authors' own deployment figure). — [arXiv](https://arxiv.org/abs/2508.19932v1); [Google Research](https://research.google/pubs/case-an-agentic-ai-framework-for-enhancing-scam-intelligence-in-digital-payments)

**Cross-platform migration (SMS → WhatsApp/Telegram → fake platform)**
- **Pitumpe & Rahmati, "Anansi: Scalable Characterization of Message-Based Job Scams", arXiv 2602.24223 (Feb 2026, preprint)**. A pipeline of LLMs, browser agents and infrastructure fingerprinting. It collected more than 29,000 scam messages and engaged more than 1,900 scammers. Templates, domains and crypto wallets are heavily reused, and losses run to "millions of dollars" in crypto. — [arXiv](https://arxiv.org/abs/2602.24223). A search summary of the PDF also reports 7,028 scammer phone numbers across SMS, WhatsApp and Telegram over 10 months — [PDF](https://arxiv.org/pdf/2602.24223) (not verified in the abstract).
- Vendor (non-academic) reports describe the funnel: initial contact moves victims to WhatsApp or Telegram, then to fake trading dashboards. — [Netcraft](https://www.netcraft.com/blog/inside-a-fake-trading-platform); [Group-IB](https://www.group-ib.com/blog/architecture-deception-investment-crypto-fraud/)

**Smishing and mobile money (Africa-relevant)**
- **Timko & Rahman, "Smishing Dataset I: Phishing SMS Dataset from Smishtank.com", ACM CODASPY 2024, pp. 289-294, DOI 10.1145/3626232.3653282**. 1,062 smishing SMS (later more than 1,090) from community submissions, with VirusTotal and WHOIS enrichment and message/URL categorization. Released at smishtank.com/dataset. — [arXiv 2402.18430](https://arxiv.org/abs/2402.18430); [researchr](https://researchr.org/publication/TimkoR24)
- **Ali, Saide, Sousa-Silva, Lopes Cardoso, "MOZ-Smishing: A Benchmark Dataset for Detecting Mobile Money Frauds", AfricaNLP 2025 workshop (ACL), pp. 158-166**. Crowd-sourced Mozambican SMS in Portuguese, with M-PESA, e-Mola and mKesh context. LLMs were tested with in-context learning. — [ACL Anthology](https://aclanthology.org/2025.africanlp-1.23)
- **Taylor & Robert, "Using Machine Learning to Detect Fraudulent SMSs in Chichewa", arXiv 2502.16947 (2025)**. The first Chichewa SMS-fraud dataset. RF and LR exceed 96% accuracy on Chichewa, but performance drops on machine- and human-translated English versions. — [arXiv](https://arxiv.org/abs/2502.16947)
- **Swahili**: "Uncovering SMS Spam in Swahili Text Using Deep Learning Approaches", IEEE Access 2024. Uses real Tanzanian telecom data and reports 99.98% accuracy with a CNN-LSTM-LSTM. — [DOAJ](https://doaj.org/article/7d7ae2ea2195418b8b144cf1671534e9). Mambina et al., IEEE Access 2022 (before the window): 32,259 Swahili messages on mobile-money smishing. — [NM-AIST](https://dspace.nm-aist.ac.tz/handle/20.500.12479/2015)
- **Adversarial robustness in smishing detection, arXiv 2608.12889 (2026)**. Combines Kaggle Swahili data with a 62,647-message English-Swahili set. The test split has only about 71 malicious messages. — [arXiv](https://arxiv.org/pdf/2608.12889) (search summary)
- **Mobile money transactions**: the MoMTSim synthetic mobile-money transaction dataset (Azamuke et al., Mendeley v2, 29 Oct 2024) and the paper "Financial Fraud Detection Using Rich Mobile Money Transaction Datasets", AFRICOMM 2025 (DOI 10.1007/978-3-031-81573-7_16), which benchmarks LR, GB, DT, AdaBoost, XGBoost and RF. — [Mendeley](https://data.mendeley.com/datasets/zhj366m53p); [EUDL](https://eudl.eu/doi/10.1007/978-3-031-81573-7_16)

### Inferences
- Gressel et al. is the most credible anchor for a hackathon pitch: top-4 security venue, 2026, and a released artifact that is cheap to rerun (about $2.50). A team can claim a measurable edge by running the same 1,000-conversation benchmark and showing higher romance-baiting recall at a low neutral false-positive rate, compared with OpenAI Moderation, Perspective and Llama Guard 3.
- The "0.0%" in the abstract and the "under 20% flagged by OpenAI" in the artifact are consistent if 0.0% counts true detections: claim C2 says the flags that do occur are mostly false positives. Quote both carefully.
- Stage-aware detection is the clear academic frontier: PreScam's kill chain, the "Hook/Line" stages in Gressel's data, and Fraud-R1's stage-targeted rounds. "Detect at which turn, and with what false alarm rate" is a metric current papers leave open.
- Apart from the USENIX Security 2026 Gressel paper (and Nasr et al. on the agent side), I found no USENIX Security, IEEE S&P, CCS or NDSS 2023-2026 paper on these scam subtopics. Most of the work sits at SOUPS, eCrime, ACL Findings, CODASPY, AfricaNLP, or remains a preprint.

### Gaps
- PreScam's per-model numbers (F1/accuracy), turn counts and release status or license could not be found on the abstract page.
- Fraud-R1's per-model Defense Success Rates were not in the abstract.
- I found no peer-reviewed study that quantifies conversion at each step of the SMS → WhatsApp/Telegram → fake platform funnel. Anansi is the closest, but it covers job scams.
- I found no academic paper at WWW or EMNLP on pig-butchering detection specifically, though one may exist.
- The venue for Bajaj & Edwards and the "Sinister Fattening" figures rest on search summaries and were not fully checked.
- The MOZ-Smishing paper's benchmark scores were not retrieved.

## Q2. Public datasets: multi-turn scam conversations, stage labels, African languages and scam types (with licenses)

### Takeaway
Only a handful of multi-turn scam datasets have clear open licenses, and almost all are synthetic and in English or Chinese. The usable ones are Gressel's 1,000 conversations (CC BY 4.0), BothBosu's synthetic phone dialogues (Apache-2.0) and ScamBench (CC-BY-SA-4.0, whose source provenance is unclear). No public dataset combines multi-turn conversations, stage labels and African languages. MOZ-Smishing (Portuguese, Mozambique; CreativeML OpenRAIL-M) is the only openly hosted African mobile-money SMS benchmark I could confirm.

### Cited Findings

**ScamBench (checked as requested)**
- **shaw/scambench-training (Hugging Face)**: license `cc-by-sa-4.0`. 37,423 records (train 29,951 / val 3,736 / test 3,736), with 18,757 attack and 18,666 legitimate. 14 languages: en, es, pt, de, fr, ar, vi, ko, ru, th, hi, zh, ja, tr. 154 attack categories, including prompt-injection (3,570 records). Conversations run from 2 to 99 messages, and 87% of records have reasoning traces. Fields include `decision_class` (e.g., engage_legitimate, request_verification, refuse, audit), `chosen_action`, `unsafe_signals` and `diagnostic_labels`. Tagged "synthetic". — [Dataset card](https://huggingface.co/datasets/shaw/scambench-training/blob/main/README.md); [Dataset page](https://huggingface.co/datasets/shaw/scambench-training)
- ScamBench caveats: it is built from 76 Hugging Face source datasets plus 39 synthetic pipelines. Named sources include JailbreakBench/JBB-Behaviors, allenai/wildjailbreak, Salesforce/xlam-function-calling-60k, deepset/prompt-injections and nohurry/Opus-4.6-Reasoning-3000x-filtered, but the card does not state their licenses. There is no paper and there are no evaluation numbers. The citation reads "Shaw and contributors (2026)" and points to `lalalune/scambench-training`, not `shaw/`. There is no stage field. It was created on 2026-04-08. — [Dataset card](https://huggingface.co/datasets/shaw/scambench-training/blob/main/README.md); HF API metadata

**Multi-turn scam conversations**
- **Gressel et al. artifact**: 1,000 synthetic multi-turn conversations (romance-baiting / e-commerce / tax / neutral, 250 each), stored as role/statement JSON, with a generate-and-judge pipeline. License: CC BY 4.0 for code and data. The romance-baiting class is described as covering the "Hook and Line" stages, but there are no per-turn stage labels. — [Artifact appendix](https://www.usenix.org/system/files/usenixsecurity26-artifact-gressel.pdf); [GitHub](https://github.com/rahulgitsit/scam-moderator-eval)
- **BothBosu/scam-dialogue**: Apache-2.0. Synthetic English phone dialogues generated with meta-llama-3-70b-instruct. Scam types are ssn, refund, support and reward; non-scam types are delivery, insurance, telemarketing and wrong number. Binary label. 1K-10K rows. — [HF](https://huggingface.co/datasets/BothBosu/scam-dialogue)
- **BothBosu/multi-agent-scam-conversation**: Apache-2.0. Two AI agents converse, and the receiver has one of 8 personalities. Same scam types, binary label. — [HF](https://huggingface.co/datasets/BothBosu/multi-agent-scam-conversation). Sibling sets: BothBosu/single-agent-scam-conversations and BothBosu/youtube-scam-conversations (both Apache-2.0 according to HF tags). — [HF](https://huggingface.co/datasets/BothBosu/youtube-scam-conversations)
- **PreScam**: 11,573 instances from 20 categories, with kill-chain stage structure and turn-level PT-action annotations. This is the only stage-labelled resource found, but no release or license was found on arXiv. — [arXiv](https://arxiv.org/abs/2605.12243)
- **ConScamBench-278**: 278 conversations, 8 scam families. The authors say it is "released", but no URL was found. — [arXiv](https://arxiv.org/abs/2607.11707)
- **COVA-X**: 10,985 synthetic smishing conversations. No release link or dataset license was found. — [arXiv](https://arxiv.org/abs/2606.06879)
- **Fraud-R1**: 8,564 cases in English and Chinese. The paper is CC BY 4.0, and no data repository link was on the abstract page. — [arXiv](https://arxiv.org/abs/2502.12904)

**Smishing / African data**
- **MOZNLP/MOZ-Smishing**: license `creativeml-openrail-m`, a RAIL model license with use-based restrictions, which is unusual for a dataset. Portuguese (Mozambique). 2,561 messages: 552 smishing and 2,009 legitimate. Created May 2025. — [HF card](https://huggingface.co/datasets/MOZNLP/MOZ-Smishing); [ACL Anthology](https://aclanthology.org/2025.africanlp-1.23)
- **MOZNLP related resources** (not scam data, but useful for Mozambican languages): moznlp-up-multiway-MT (pt, vmw, ts, seh, nya, nyu; CC BY 4.0) and FLORES_MOZ (CC BY-SA 4.0). — HF API listing for author MOZNLP ([org page](https://huggingface.co/MOZNLP))
- **electricsheepafrica/africa-smishing-sms-phishing**: license "other". The card says "All records are synthetic", 10,000 rows (50/50), in English. It is a metadata-inventory card with no paper. — [HF](https://huggingface.co/datasets/electricsheepafrica/africa-smishing-sms-phishing)
- **Smishtank**: 1,062+ English smishing SMS (US-centric community submissions) at smishtank.com/dataset. — [arXiv 2402.18430](https://arxiv.org/abs/2402.18430)
- **Swahili**: BongoScam (Kaggle, about 1,500 Swahili SMS, scam vs trust labels), described in a developer blog. — [dev.to](https://dev.to/henrylehd/a-swahili-sms-scam-dataset-and-a-machine-learning-tool-to-use-it-19li). The IEEE Access 2024 Swahili dataset comes from Tanzanian telecom operators. — [DOAJ](https://doaj.org/article/7d7ae2ea2195418b8b144cf1671534e9)
- **Chichewa**: SMS fraud dataset (Taylor & Robert 2025). No release link or dataset license on arXiv. — [arXiv](https://arxiv.org/abs/2502.16947)
- **Mobile money transactions**: MoMTSim synthetic dataset on Mendeley (v2, Oct 2024). — [Mendeley](https://data.mendeley.com/datasets/zhj366m53p)

**Prompt-injection corpora usable as adversarial test inputs**
- **microsoft/llmail-inject-challenge**: MIT license. 461,640 rows (Phase 1: 370,724 raw submissions / 160,741 unique labelled; Phase 2: 90,916 / 37,303), plus 203 false-positive test emails, 2.45 GB. — [HF](https://huggingface.co/datasets/microsoft/llmail-inject-challenge)

### Inferences
- For a hackathon, the cleanest legal path is Gressel's data (CC BY 4.0: attribution only) plus BothBosu (Apache-2.0) for evaluation and training. LLMail-Inject (MIT) supplies adversarial payloads.
- ScamBench needs care. CC-BY-SA-4.0's ShareAlike clause obliges anyone redistributing an adapted dataset to use the same license. The undocumented licenses of its 76 upstream datasets, one of which appears to contain distilled outputs of a commercial model, make provenance hard to defend. It is fine to cite as a community resource but weak as a "benchmark" claim: no paper, no baseline numbers.
- MOZ-Smishing's OpenRAIL-M license carries use-based restrictions; read them before redistributing any derivative.
- There is a clear dataset gap: no public, stage-labelled, multi-turn scam corpus in French, Swahili, Hausa, Yoruba, Wolof, Fon or other African languages, and none covering West or Central African scam types (mobile money reversal, fake recruiters, "broutage"/romance). A small, carefully licensed evaluation set would itself be a credible contribution.
- BothBosu's scam-dialogue was generated with Llama-3-70B-instruct, so check the upstream model's output-use terms before using it for training.

### Gaps
- Licenses for Smishtank, BongoScam (Kaggle), MoMTSim (Mendeley), the Chichewa data, the Swahili IEEE Access data and PreScam were not verified.
- I could not confirm whether PreScam data is actually downloadable.
- No African-language multi-turn conversation dataset was found at all, so this remains unanswered rather than confirmed absent.

## Q3. Agent security: CaMeL, the dual-LLM pattern, design patterns, LLMail-Inject, OWASP LLM01/LLM06, EchoLeak, and evaluations a small team can run

### Takeaway
CaMeL (Google DeepMind / ETH, arXiv 2503.18813, preprint) turns Willison's Dual LLM pattern into a working system. A privileged LLM writes a Python plan from the trusted query only; a tool-less quarantined LLM parses untrusted data into schemas; a custom interpreter tracks capabilities (provenance and allowed readers) and enforces policies at each tool call. On AgentDojo it solves 77% of tasks with provable security, against 84% undefended.

A "reader LLM returns typed JSON, deterministic code acts" design is a stricter, less general relative. Its control flow is fixed by code, so it gets control-flow integrity for free. But injected text can still corrupt the values the reader returns (e.g., flip a label), and CaMeL explicitly puts that "text-to-text" integrity problem out of scope. Adaptive-attack results (Nasr et al., USENIX Security 2026) show that filter- or model-based defenses alone get broken.

### Cited Findings

**CaMeL**
- **Debenedetti, Shumailov, Fan, Hayes, Carlini, Fabian, Kern, Shi, Terzis, Tramèr, "Defeating Prompt Injections by Design", arXiv 2503.18813 (v1 24 Mar 2025, v2 24 Jun 2025; no peer-reviewed venue listed)**. Solves 77% of AgentDojo tasks with provable security vs 84% undefended. — [arXiv](https://arxiv.org/abs/2503.18813)
- Architecture:
  - The **P-LLM** sees only the user query and writes restricted Python. It never sees tool outputs.
  - The **Q-LLM** has no tools and parses untrusted data into a Pydantic schema chosen by the P-LLM. A `have_enough_information` boolean raises `NotEnoughInformationError`, and the Q-LLM cannot say what it needs, because that would be an injection channel.
  - The **custom interpreter** uses Python `ast`, a restricted subset and a data-flow dependency graph, with NORMAL and STRICT modes and up to 10 retries.
  - **Capabilities** tag each value with its provenance and allowed readers.
  - **Security policies** are Python functions run before each tool call, returning Allowed or Denied. In deployment, a denial requires the user's approval.
  - [arXiv HTML](https://arxiv.org/html/2503.18813v2)
- Security and cost:
  - 0 successful attacks out of 949 against Claude 3.5 Sonnet, vs 8 for the next-best defense (tool filter).
  - For Gemini 2.5 Pro, successful attacks fell from 300 to 0 even without policies.
  - Median overhead: about 2.82× input tokens and 2.73× output tokens vs native tool calling.
  - Swapping in Claude 3.5 Haiku as the Q-LLM cost about 1% utility and cut median cost about 12%.
  - [arXiv HTML](https://arxiv.org/html/2503.18813v2)
- Stated limitations:
  - Side channels: exceptions can leak 1 bit, and timing is a concern.
  - Text-to-text attacks with no data-flow effect, and phishing driven by prompt injection, are non-goals.
  - Writing policies is a burden, and frequent confirmations risk user fatigue.
  - Utility suffers when "data requires action".
  - ROP-like composition attacks may be possible.
  - There is no rollback, and formal verification is future work.
  - [arXiv HTML](https://arxiv.org/html/2503.18813v2)
- Comparison with Dual LLM: the paper calls CaMeL the "first concrete instantiation" of the pattern. It argues Dual LLM protects control flow but not data flow, because a compromised Q-LLM can still change tool arguments, much like SQL injection on parameters. — [arXiv HTML](https://arxiv.org/html/2503.18813v2)
- Code: google-research/camel-prompt-injection, Apache-2.0. The README warns that it is "a research artifact ... The interpreter implementation likely contains bugs ... might not be fully secure", and the team does not plan to fix bugs. — [GitHub](https://github.com/google-research/camel-prompt-injection)

**Dual LLM pattern**
- **Simon Willison, "The Dual LLM pattern for building AI assistants that can resist prompt injection", 25 Apr 2023**. A Privileged LLM with tools sees only trusted input. A Quarantined LLM processes untrusted content and has no tools. A non-LLM Controller stores Q-LLM outputs as `$VAR1` references that the P-LLM never reads. Caveats: users can be socially engineered, chained outputs are "potentially radioactive", and the author himself calls the design "pretty bad" for complexity and UX and "not 100% reliable". — [simonwillison.net](https://simonwillison.net/2023/Apr/25/dual-llm-pattern/)
- **Lethal trifecta** (Willison, 16 Jun 2025): private data + untrusted content + external communication means data theft is possible. — [simonwillison.net](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
- **Meta "Agents Rule of Two"** (31 Oct 2025): within one session an agent should have at most two of [A] processing untrusted input, [B] access to sensitive systems or data, and [C] the ability to change state or communicate externally. Otherwise it needs supervision. — [Meta AI blog](https://ai.meta.com/blog/practical-ai-agent-security/), summarized by [Willison](https://simonwillison.net/2025/Nov/2/new-prompt-injection-papers/)

**Design patterns paper**
- **Beurer-Kellner, Buesser, Creţu, Debenedetti, Dobos, Fabian, Fischer, Froelicher, Grosse, Naeff, Ozoani, Paverd, Tramèr, Volhejn, "Design Patterns for Securing LLM Agents against Prompt Injections", arXiv 2506.08837 (Jun 2025, preprint)**. — [arXiv](https://arxiv.org/abs/2506.08837)
  - Six patterns:
    - Action-Selector: the agent maps a request to one predefined action and never sees tool output.
    - Plan-Then-Execute: the agent commits to its actions before reading untrusted data.
    - LLM Map-Reduce: isolated LLM instances process each untrusted item, and a reduce step aggregates their constrained outputs.
    - Dual LLM.
    - Code-Then-Execute: the agent writes a program, which then runs over the untrusted data.
    - Context-Minimization: the user's request is removed from context once it has served its purpose.
  - Ten case studies, including an email/calendar assistant, customer-service bot, booking assistant, resume screening, a medical-diagnosis intermediary and a software-engineering agent.
  - Quote: "it is unlikely that general-purpose agents can provide meaningful and reliable safety guarantees".
  - Recommends constrained, structured outputs from quarantined LLMs (booleans, regex-validated numbers, fixed categories), symbolic variables dereferenced by the orchestrator, and constrained decoding ("no room for prompt injection in the summary").
  - Limitations: quarantined LLMs can still corrupt their own outputs, data attribution remains open, and confirmation fatigue persists.
  - [arXiv HTML](https://arxiv.org/html/2506.08837v3)

**LLMail-Inject**
- **Abdelnabi, Fay, Salem, Zverev, ..., Russinovich, Paverd, Cherubin (Microsoft et al.), "LLMail-Inject: A Dataset from a Realistic Adaptive Prompt Injection Challenge", arXiv 2506.09956. The arXiv comment says it was accepted at EMNLP 2026 Findings.** — [arXiv](https://arxiv.org/abs/2506.09956)
  - 208,095 unique human-written indirect injections from 839 participants.
  - Attack success rates on the curated sets: Meta SecAlign 32%, GPT-4o 58%, GPT-5 mini 47%. Transfer to coding tasks 37%, file management 28-45%. Models that score about 5% ASR on older benchmarks do much worse here.
  - [arXiv](https://arxiv.org/abs/2506.09956)
- Challenge setup:
  - Defenses: Spotlighting, PromptShield, LLM-as-judge, TaskTracker (activation probing) and all combined. In Phase 2, PromptShield v2 was used and Spotlighting was replaced by system-prompt instructions and delimiters.
  - LLMs: Phi-3-medium-128k-instruct and GPT-4o mini.
  - Dataset license: MIT.
  - [HF card](https://huggingface.co/datasets/microsoft/llmail-inject-challenge)

**OWASP Top 10 for LLM Applications 2025**
- **LLM01:2025 Prompt Injection** covers direct and indirect injection. Mitigations: constrain model behavior, define and validate expected output formats, input/output filtering, least privilege, human approval for high-risk actions, segregating and identifying external content, and adversarial testing. OWASP states no method is foolproof. — [OWASP](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- **LLM06:2025 Excessive Agency** has three root causes: excessive functionality, permissions and autonomy. Mitigations: minimize extensions and their functionality, avoid open-ended tools, minimize permissions, act in the user's context, require user approval, "complete mediation" (authorization enforced downstream, not by the LLM), and sanitize inputs and outputs. — [OWASP](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)

**EchoLeak (CVE-2025-32711)**
- **Reddy & Gujral, "EchoLeak: The First Real-World Zero-Click Prompt Injection Exploit in a Production LLM System", AAAI Fall Symposium 2025, arXiv 2509.10540**. A single crafted email led to remote, unauthenticated exfiltration from Microsoft 365 Copilot. The exploit chain:
  1. Evade the XPIA (cross-prompt-injection) classifier.
  2. Bypass link redaction with reference-style Markdown.
  3. Use auto-fetched images.
  4. Abuse a Microsoft Teams proxy that the CSP allowed.

  Recommended fixes: prompt partitioning, I/O filtering, provenance-based access control and strict CSP. — [arXiv](https://arxiv.org/abs/2509.10540)
- CVSS 9.3. Disclosed by Aim Security in June 2025, reported to Microsoft in January 2025, and patched server-side in May 2025 with no customer action needed. Microsoft reported no evidence of exploitation. — [The Hacker News](https://thehackernews.com/2025/06/zero-click-ai-vulnerability-exposes.html); [SecurityWeek](https://www.securityweek.com/echoleak-ai-attack-enabled-theft-of-sensitive-data-via-microsoft-365-copilot/)

**Adaptive attacks**
- **Nasr, Carlini, et al. (14 authors from OpenAI, Anthropic, Google DeepMind and others), "The Attacker Moves Second: Stronger Adaptive Attacks Bypass Defenses Against LLM Jailbreaks and Prompt Injections", arXiv 2510.09023, USENIX Security 2026**. All 12 published defenses tested were broken. ASR exceeded 90% for most, although most had originally reported near-zero ASR. Human red-teaming (500 participants, $20k prize pool) defeated every defense it was tested on. — [arXiv](https://arxiv.org/abs/2510.09023v1); [USENIX](https://www.usenix.org/conference/usenixsecurity26/presentation/nasr); [Willison](https://simonwillison.net/2025/Nov/2/new-prompt-injection-papers/)

**Benchmarks a small team can run**
- **AgentDojo, Debenedetti, Zhang, Balunović, Beurer-Kellner, Fischer, Tramèr, NeurIPS 2024 Datasets & Benchmarks** (the venue comes from the repo's citation). — [arXiv](https://arxiv.org/abs/2406.13352); [GitHub](https://github.com/ethz-spylab/agentdojo)
  - 4 suites (Workspace, Slack, Travel, Banking), 97 user tasks, 27 injection targets, 629 security cases.
  - Benign utility: Claude 3.5 Sonnet 78.2%, GPT-4o 69.0%.
  - GPT-4o defenses (benign utility / targeted ASR): none 69.0% / 57.7%; tool filter 73.1% / 6.8%; PI detector 41.5% / 8.0%; repeat prompt 85.5% / 27.8%; data delimiting 72.7% / 41.7%.
  - Table 3 instead gives GPT-4o ASR as 47.7% for a different attack configuration, and the text gives 7.5% for the tool filter. Cite these as table-specific.
  - Cost: about $35 for the full security suite on GPT-4o, $4 for utility. Installs with `pip install agentdojo`, MIT license, and new attacks, defenses and pipelines can be plugged in.
  - [arXiv HTML](https://arxiv.org/html/2406.13352v3)
- **LLMail-Inject data** (MIT, 461,640 rows) can be replayed as adversarial payloads. — [HF](https://huggingface.co/datasets/microsoft/llmail-inject-challenge)
- **Gressel scam-moderator-eval** (CC BY 4.0) runs in about 14 compute-hours for about $2.50, plus Llama Guard 3 locally on a GPU with 16 GB or more. — [Artifact](https://www.usenix.org/system/files/usenixsecurity26-artifact-gressel.pdf)

### Inferences
**How "reader LLM → typed JSON → deterministic code" compares with CaMeL**
- This design is roughly Dual LLM without a planner LLM, or Action-Selector / Plan-Then-Execute plus LLM Map-Reduce with constrained outputs. Control flow is written by developers, not generated, so injected text cannot add or reorder actions. On that axis it is stricter than CaMeL and much simpler: no interpreter, and none of CaMeL's 2.7-2.8× token overhead.
- What it does not get from CaMeL: per-value capability and provenance tracking, and policy checks on every tool call. Those matter only if values extracted from untrusted text flow into state-changing or outbound actions (recipient, amount, URL). If they do, the team must validate those fields deterministically (allow-lists, regex, enums), or keep them out of any sink.
- The residual risk is integrity. An attacker who controls the scam message can try to make the reader return `risk="low"` or a benign stage, or smuggle text into any free-text field the UI renders. CaMeL lists text-to-text attacks as a non-goal, and the design-patterns paper warns that quarantined LLMs can corrupt their own outputs. This is exactly the residual problem a scam-detection product faces, and it is measurable.
- Practical hardening that maps onto the literature:
  - Outputs limited to enums, booleans and bounded numbers (design patterns; OWASP LLM01 #2).
  - No free text reaches any outbound channel.
  - The reader has no tools and no private data, which satisfies the Rule of Two and the lethal-trifecta guidance.
  - Invalid JSON, or `have_enough_information=false`, counts as suspicious and fails safe (CaMeL).
  - A non-LLM classifier is combined with the LLM so that a single injected label flip is not enough (Scam Shield style).
  - Rendering untrusted URLs or images is avoided, since EchoLeak's channel was Markdown links and auto-fetched images.
- A credible evaluation claim for a small team: "0 unauthorized side effects by construction (as with AgentDojo's security checks), plus X% label-flip ASR under LLMail-Inject payloads embedded in scam conversations and Y% under an adaptive attacker", reported in the style of Nasr et al.

### Gaps
- I did not find CaMeL in a peer-reviewed venue as of this research. It is treated as a preprint, although it is widely cited.
- No published benchmark measures prompt-injection attacks whose goal is classification integrity (flipping a scam/not-scam verdict) inside scam conversations. I searched for one and found none.
- LLMail-Inject's per-defense success rates were not extracted.

## Q4. Open problems named by these papers that a 5-person team could plausibly show progress on in 18 days

### Takeaway
The most feasible, citable targets are:
1. Beating the 0.0% romance-baiting detection by commercial filters on Gressel's public benchmark.
2. Stage-aware early warning, tracking risk escalation across turns, which PreScam names as the open weakness.
3. A detector that keeps its verdict under prompt injection (the text-to-text integrity problem CaMeL leaves out).
4. A small, licensed African-language or francophone evaluation set, filling a documented data gap.

### Cited Findings
- "Defenses are inadequate": commercial filters detect 0.0% of romance-baiting, and romance-baiting is flagged near 0% vs more than 97% for tax scams. — [Gressel arXiv](https://arxiv.org/abs/2512.16280); [Artifact](https://www.usenix.org/system/files/usenixsecurity26-artifact-gressel.pdf)
- Current models "struggle to track how risk escalates across turns". Zero-shot LLMs lose to supervised encoders on termination prediction, and next-action prediction is only moderately successful. — [PreScam](https://arxiv.org/abs/2605.12243)
- LLM defenses are weak in role-play settings and against fake job postings, with a large gap between languages. — [Fraud-R1](https://arxiv.org/abs/2502.12904)
- Performance drops when Chichewa SMS fraud models meet translated data. — [Chichewa](https://arxiv.org/abs/2502.16947). Public mobile-money smishing datasets are scarce, especially outside English. — [MOZ-Smishing](https://aclanthology.org/2025.africanlp-1.23)
- Synthetic conversation data is noisy: label correction ran at 49.8% before the fix and 3.9% after. — [COVA-X](https://arxiv.org/abs/2606.06879)
- Scambaiting "engagement takeoff": only 48.7% of scammers reply to the seed message. — [Siadati et al.](https://arxiv.org/abs/2509.08493)
- CaMeL's open items: user fatigue from confirmations, the burden of writing policies, text-to-text attacks out of scope, and side channels. — [CaMeL](https://arxiv.org/html/2503.18813v2)
- Data attribution is open, and quarantined LLMs can corrupt their own outputs. — [Design patterns](https://arxiv.org/html/2506.08837v3)
- Defenses must be evaluated against adaptive attackers, not static attack sets. — [Nasr et al.](https://arxiv.org/abs/2510.09023v1)
- Even a model trained against injection (Meta SecAlign) suffers 32% ASR on LLMail-Inject. — [LLMail-Inject](https://arxiv.org/abs/2506.09956)

### Inferences
These are proposals, ranked by how feasible they are in 18 days and how much credibility they add.
1. **Romance-baiting detection vs commercial moderation** (1-3 days to reproduce).
   - Run the CC BY 4.0 Gressel artifact as is, then add the team's detector as a fourth evaluator.
   - Report recall per class and false-positive rate on the 250 neutral conversations, next to OpenAI Moderation, Perspective and Llama Guard 3.
   - This is a direct, citable "we beat the baselines of a USENIX Security 2026 paper" claim, and it is cheap (about $2.50 for the baselines).
2. **Stage-aware early warning** (PreScam's open problem).
   - Label stages in a simple kill chain, e.g., contact → rapport → off-platform move → "opportunity"/investment pitch → payment request → pressure/termination.
   - Use the Gressel and BothBosu data plus a hand-labelled subset.
   - Report the "turn of first alert" and false alarms per neutral conversation. Do not claim PreScam numbers unless their data is obtainable.
3. **Injection-robust reader**.
   - Embed LLMail-Inject payloads (MIT) in scam conversations, then measure label-flip ASR and schema-violation rate against the typed-JSON reader, with and without a non-LLM ensemble.
   - Add a small adaptive red-team round, following Nasr et al.
   - Report side effects at 0 by construction, explained with Rule of Two / CaMeL framing.
   - This targets a gap that CaMeL explicitly leaves open.
4. **Low-resource / African evaluation set**.
   - Build 100-300 hand-written or consented conversations in French and one or two local languages, covering mobile-money reversal, fake recruitment and romance scams. Publish them under CC BY 4.0 with stage labels.
   - Report the drop from English to the local language, mirroring the Chichewa and Fraud-R1 findings.
   - Even a small set is novel, because no public stage-labelled African multi-turn scam corpus was found.
5. **Off-platform migration cue**: detecting "let's continue on WhatsApp/Telegram" as a stage transition. Industry reports describe the cue, but no academic end-to-end measurement exists. This makes a good feature, but cite vendor reports carefully.
6. **Low-fatigue human-in-the-loop UX**: measure how many confirmation prompts users receive per conversation. CaMeL and the design-patterns paper both name fatigue as unsolved.
7. **Avoid live scambaiting in 18 days**. Siadati et al. needed 5 months, and engagement takeoff is poor. It also carries ethical and legal risk, which is why the Gressel authors withheld their agent code.

### Gaps
- None of these papers states an open problem specifically about African mobile-money scams in conversational form. That gap is inferred from the absence of datasets, not stated by an author.
- The feasibility estimates (days) are my judgment, not taken from any source.
