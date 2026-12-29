# Style profile: the four exemplar papers

The evidence behind [academic-paper-style](../SKILL.md). The principal chose the papers on 2026-12-13. Quotes are verbatim, in `>` blocks so `text_check.py` skips them; line numbers refer to the extracted text in `output/.runs/20261213-academic-writing-skill/sources/`.

| Key | Paper | Venue |
|---|---|---|
| p1 | Rahaman, Goyal, Gondal, Wüthrich, Bauer, Sharma, Bengio, Schölkopf: *Spatially Structured Recurrent Modules* | arXiv 2007.06533 (2020) |
| p2 | Gondal, Rahaman, Joshi, Gehler, Bengio, Locatello, Schölkopf: *Dynamic Inference with Neural Interpreters* | NeurIPS 2021 |
| p3 | Hjelm, Fedorov, Lavoie-Marchildon, Grewal, Bachman, Trischler, Bengio: *Learning Deep Representations by Mutual Information Estimation and Maximization* | ICLR 2019 |
| p4 | Han, Rebuffi, Ehrhardt, Vedaldi, Zisserman: *Automatically Discovering and Learning New Visual Categories with Ranking Statistics* | ICLR 2020 |

## Measured profile

Measured by `output/.runs/20261213-academic-writing-skill/stylo_clean.py` on clean prose only: introduction, related work and conclusion, with captions, equations and affiliations removed. Rates are per 1,000 words. The regexes count surface patterns, so treat them as ranges.

| | p1 | p2 | p3 | p4 | plain-english target |
|---|---|---|---|---|---|
| words measured | 1,734 | 1,350 | 1,284 | 1,582 | |
| sentence length, median | 31 | 22.5 | 27 | 21 | 8 to 22 |
| sentence length, middle half | 25 to 40 | 17 to 31 | 18 to 37 | 17 to 28 | |
| share of sentences > 35 words | 38% | 15% | 26% | 9% | |
| share of sentences < 10 words | 2% | 7% | 2% | 6% | |
| we / our / us | 15.0 | 13.3 | 17.1 | 17.7 | |
| hedges (may, might, could, suggest, likely ...) | 6.9 | 3.0 | 2.3 | 0.6 | |
| boosters (significantly, clearly, crucially ...) | 1.2 | 0.0 | 2.3 | 2.5 | |
| dashes as a style device | 0.0 | 0.7 | 0.0 | 0.0 | at most 1 per page |
| opening parentheses | 30.0 | 14.8 | 38.9 | 29.7 | |
| contrast markers (however, in contrast, unlike, whereas, rather than) | 4.0 | 5.9 | 1.6 | 5.7 | at most 1 per page |
| reader signposts (note that, recall, consider, in particular, namely) | 5.2 | 3.0 | 1.6 | 5.1 | |

On all running text (method and experiments included, captions partly leaking in), the medians were 22 to 29 words and "leverage" appeared 0.6 to 0.8 times per 1,000 words in every paper. No paper uses first-person singular.

## What the profile says

- **Long, qualified sentences.** The middle half of the sentences runs 17 to 40 words. The length comes from conditions and glosses carried in place, not from stacked clauses: participles ("resulting in"), relative clauses and parentheses.
- **"We" carries the paper.** About 15 per 1,000 words: "we find", "we propose", "we observe", "we only assume".
- **Claims are calibrated, rarely boosted.** Hedges sit on what is untested, boosters on what was measured.
- **Contrast belongs to positioning.** Contrast markers cluster in related work and method choices, where the paper sets itself against prior work.
- **Almost no dashes; many parentheses.** Glosses, abbreviations, examples and section pointers go in parentheses.

## Exemplars by move

**Abstract: field fact, limitation, contribution, mechanism, calibrated result**
> Modern neural network architectures can leverage large amounts of data to generalize well within the training distribution. However, they are less capable of systematic generalization to data drawn from unseen but related distributions, a feat that is hypothesized to require compositional reasoning and reuse of knowledge. In this work, we present Neural Interpreters, an architecture that factorizes inference in a self-attention network as a system of modules, which we call functions. (p2:5–11)

> In the former, we show that Neural Interpreters perform on par with the vision transformer using fewer parameters, while being transferrable to a new task in a sample efficient manner. In the latter, we find that Neural Interpreters are competitive with respect to the state-of-the-art in terms of systematic generalization. (p2:15–18)

**Introduction: a specific opening claim**
> One core objective of deep learning is to discover useful representations, and the simple idea explored here is to train a representation-learning function, i.e. an encoder, to maximize the mutual information (MI) between its inputs and outputs. (p3:32–34)

> Modern machine learning systems can match or surpass human-level performance in tasks such as image classification (Deng et al., 2009), but at the cost of collecting large quantities of annotated training data. (p4:27–29)

**Introduction: a running example that returns**
> As an illustrative example, consider a grid of traffic intersections, wherein traffic flows from a given intersection to the adjacent ones, and the actions taken by some "agent", say an autonomous vehicle, may at first only affect its immediate surroundings. (p1:45–49)

> Reconsidering the traffic grid example: the proposed strategy results in a model that can potentially learn to abstract (say) entire avenues with a single sub-system. (p1:103–106)

**Introduction: the gap, cited and hedged**
> Such rigidity in how computation is reused is believed to be one of the reasons current deep neural networks are less capable of systematically generalizing to problems not encountered during training [4, 33, 39]. (p2:43–45)

**Introduction: the idea in enumerated steps**
> To implement this scheme, we will model the sub-systems as independent recurrent neural networks (RNNs) that interact sparsely via a bottleneck of attention (Goyal et al., 2019), but extend this idea along two salient dimensions. First, we relax the assumption that the interaction topology between sub-systems (i.e., RNNs) is all-to-all [...] (p1:114–119)

**Introduction: contributions, verb first, with what was shown**
> Contributions. (a) We propose a new class of models, which we call Spatially Structured Recurrent Modules or S2RMs, which perform attention-driven spatially local modular computations. (b) We evaluate S2RMs (along with several strong baselines) on a selection of challenging problems to find that S2RMs are robust to the number of available observations and can generalize to novel tasks. (p1:177–183)

**Method: formal, then plain**
> Informally, o can be interpreted as the world state of the system; together with a spatial location x ∈ X, it gives the local observation O = o(x) ∈ O. (p1:194–196)

**Method: assumptions declared with their limits**
> These assumptions will ultimately inform the inductive biases we select for the model (proposed in Section 4); nevertheless, we remark beforehand that as with any inductive bias, their applicability is subject to the properties of the system being modeled and the objectives being optimized. (p1:225–230)

**Method: the obvious alternative, why it fails, the choice, what is swappable**
> Given that we have a certain number of labelled images Dl at our disposal, the obvious idea is to use these labels to bootstrap the representation Φ by minimizing a standard supervised objective such as the cross-entropy loss. However, experiments show that this causes the representation to overly-specialize for the classes in Dl, providing a poor representation of the new classes in Du. Thus we resist the temptation of using the labels right away and use instead a self-supervised learning method to bootstrap the representation Φ. (p4:103–110)

> We use the RotNet (Gidaris et al., 2018) approach due to its simplicity and efficacy, but any self-supervised method could be used instead. (p4:116–117)

**Experiments: questions first, hypotheses with reasoning, results tied back**
> The questions we seek to answer are the following. (a) Can Neural Interpreters learn reusable computational units, given a number of training tasks that can in principle be solved with a fixed set of primitives? (Section 4.1) (p2:309–312)

> If Neural Interpreters obtain a useful modularization of the problem, we should expect it to be able to adapt faster to the K-MNIST dataset than a non-modular baseline like the ViT. (p2:461–464)

> This observation supports hypothesis (1). Further, in Figure 6, we establish a baseline where the functions pretrained on the digits dataset are destroyed prior to adaptation. (p2:486–487)

**Experiments: bounded results with numbers and conditions**
> Results. Figure 6 shows that S2RMs remain robust when fewer agents supply their observations to the world model, whereas Table 1 shows that S2GRU outperforms the baselines in the OOD scenario 1s2z but is matched by RMCs in 5s3z (see Appendix C.2 for details). (p1:792–796)

> For example, the full method has ACC 90.4% on CIFAR-10, while removing BCE causes the ACC to drop to 26.2%. (p4:278–279)

> We only show baselines that achieve similar or better validation scores than S2RMs [...] (p1:787–788)

**Related work: theme, what it does, how ours differs**
> Unlike some of these methods, Neural Interpreters (NI) neither require domain knowledge nor object-centric representations. (p2:282–283)

> Closer to Neural Interpreters, Switch Transformers (STs) [18] employ a mixture of experts framework where experts specialize across tokens, guided by a routing scheme which activates only one expert per token. However, STs focus more on dynamically selecting experts, whereas Neural Interpreters focus on dynamically composing available experts. (p2:301–304)

**Related work: conceding priority, crediting concurrent work**
> Leveraging known structure in the input when designing objectives based on MI maximization is nothing new (Becker, 1992; 1996; Wiskott & Sejnowski, 2002), and some very recent works also follow this intuition. (p3:98–100)

> Proposed independently of DIM, Contrastive Predictive Coding (CPC, Oord et al., 2018) is a MI-based approach that, like DIM, maximizes MI between global and local representation pairs. CPC shares some motivations and computations with DIM, but there are important ways in which CPC and DIM differ. (p3:106–109)

**Conclusion: one-sentence restatement, evidence, specific future work**
> We proposed Spatially Structured Recurrent Modules, a new class of models constructed to jointly leverage both spatial and modular structure in data, and explored its potential in the challenging problem setting of predicting the forward dynamics from partial observations at known spatial locations. (p1:798–802)

> One line of work could leverage the capacity extension capability of Neural Interpreters in a continual learning setting, thereby enabling continuous integration of knowledge in a neural model. (p2:618–620)

## Copied on purpose, and left out on purpose

- **Copy:** the move order, "we" plus the present tense, definitions with "which we call", inline (a)/(b) lists, run-in paragraph headings, hypotheses tied back by number, bounded results, fair credit to prior work.
- **Leave out:** "we are the first to apply" (p4:448), "by a significant margin" (p4 abstract), "drastic improvement" (p4 conclusion), "multiple exciting avenues" and "of paramount importance" (p2:618–622), and "leverage" as a verb (all four). They oversell or clash with plain-english, and the rest of the profile works without them.
- **Author-group habits (p1 and p2 only):** "Gist:" caption takeaways, "Role:" component summaries, the spectrum with two extremes and a middle ground. Use them when they fit.
