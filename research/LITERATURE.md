# Targeted literature review

This review relates the six papers in the blueprint to the design. It does not establish novelty or external validity.

## Feedback and observation

Chaney, Stewart and Engelhardt investigate how training on recommendations shaped by earlier models can change consumption patterns and utility. Their design motivates comparing rankings against controlled alternatives and separating utility from the responses used to train a ranker. Garden keeps the original interest vector and reports utility under that reference even as preferences evolve. It does not estimate how much confounding occurs on a real service. [How Algorithmic Confounding in Recommendation Systems Increases Homogeneity and Decreases Utility](https://arxiv.org/abs/1710.11214).

Ie and colleagues provide a configurable environment for sequential recommendation with latent state and user-choice mechanisms. The key design lesson here is to vary response and preference dynamics explicitly. Garden fixes one examination mechanism and varies response intensity. Additional choice families would be needed before claiming robustness across all interaction models. [RecSim](https://arxiv.org/abs/1909.04847).

Mladenov and colleagues describe probabilistic simulation for multi-agent ecosystems and uncertainty modeling. Garden addresses a narrower question by using common random draws within branches and independent populations for intervals. Such intervals quantify variation across synthetic seeds conditional on fixed parameters. They do not integrate uncertainty about the underlying behavioral theory. [RecSim NG](https://arxiv.org/abs/2103.08057).

## Exposure and supply

Singh and Joachims formulate exposure allocation as an explicit constraint in ranking. Garden's exposure policy instead uses a bounded score bonus and measures position-weighted outcomes. A lower HHI alone cannot establish fairness or equal merit. [Fairness of Exposure in Rankings](https://arxiv.org/abs/1802.07281).

Hu and colleagues analyze intertemporal incentives for producer effort in a game with online recommendation. Garden implements a specific local response rule with convex cost. A producer sees only its own clicks and costs when adjusting effort. Any resulting effort path is an outcome of that rule, without strategic optimization or an equilibrium guarantee. [Incentivizing High-Quality Content in Online Recommender Systems](https://arxiv.org/abs/2306.07479).

Jagadeesan, Garg and Steinhardt study producer equilibria in recommender systems. Garden uses finite time, inertial topic changes and replacement after losses. Long-lived concentration in the experiment does not demonstrate convergence to an equilibrium. [Supply-Side Equilibria in Recommender Systems](https://papers.neurips.cc/paper_files/paper/2023/hash/2f1486343c2c942a617e4f5bb0cc64c8-Abstract-Conference.html).

## Interpretation

The useful comparison is between matched policy paths, including a late switch and a from-start alternative. The differences are model-conditional. The simulation has no observed human welfare outcomes, calibrated revenue process or independently validated behavioral parameters. No recommendation about real people or platforms follows from these estimates.

