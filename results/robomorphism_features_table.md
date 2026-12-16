# Robomorphism feature tests (LaTeX)

All 65 robot features tested against the robomorphism score, from
`data/pl_ratings.csv` and `data/combined/RobotDescriptors.csv`.
36 are significant at Benjamini--Hochberg FDR $p_{corr} < 0.05$ and are
marked with an asterisk; the rest are listed so the multiple-comparison
denominator (65 tests) and the near-misses are on the record. The
companion figure plots only the significant binary features. Regenerate with
`python analysis/determine_important_robomorphic_features.py --save`.

Grouped by test: 52 binary (Welch's $t$), 6 count and
3 continuous (Spearman), 4 categorical
(Kruskal--Wallis). The
binary set is split across two tables so it stays at a readable size and each
table fits inside one column; long feature names wrap rather than pushing the
table past the column edge.

`$n$` is present/absent for binary features and the number of robots with a
usable value for the rest -- height, weight and year are unrecorded for some
robots, so their $n$ is below the full sample.

## Binary features

```latex
\begin{table}[t]
\centering
\setlength{\tabcolsep}{2pt}
\small
\caption{Binary robot features tested against the robomorphism score (Welch's $t$), 1 of 2, ordered by effect. $n$ is present/absent; $\Delta$ is the difference in mean robomorphism score (present $-$ absent). \textbf{*}~significant at Benjamini--Hochberg FDR $p_{corr} < 0.05$. $\kappa$ is Cohen's kappa between the two raters' final codings, after a review round in which disagreements were adjudicated against each robot's image; it describes the agreement of the labels used here rather than independent first-pass agreement. It covers all 201 robots for the features added in this work and only the 35 newly coded robots for those inherited from MUFaSAA, whose remaining rows have a single coder. ``n/a'' marks a feature with no variance, for which $\kappa$ is undefined; ``---'' marks a column that was not rater-coded.}
\label{tab:features-binary-1}
\begin{tabular}{p{0.30\columnwidth}rrrrr}
\toprule
Feature                   &    $n$ & $\Delta$ &     $p$ &         $p_{corr}$ & $\kappa$ \\
\midrule
Hard exterior             & 181/20 &  $+46.2$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Plastic exterior          & 172/29 &  $+33.1$ & $<$.001 & $<$.001~\textbf{*} &     0.94 \\
Can move                  & 143/58 &  $+25.0$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
High shoulder-waist ratio & 39/162 &  $+21.8$ & $<$.001 & $<$.001~\textbf{*} &     0.91 \\
Humanoid embodiment       & 120/81 &  $+20.0$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
High waist-hip ratio      & 27/174 &  $+19.2$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Mechanical embodiment     & 129/72 &  $+16.6$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
High shoulder-hip ratio   & 17/184 &  $+16.5$ & $<$.001 &    .001~\textbf{*} &     1.00 \\
Chest                     & 155/46 &  $+16.5$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Exposed motors            & 25/176 &  $+16.2$ & $<$.001 & $<$.001~\textbf{*} &     0.98 \\
Sensors                   & 98/103 &  $+15.4$ & $<$.001 & $<$.001~\textbf{*} &     0.97 \\
White                     & 129/72 &  $+14.8$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Exposed wires             & 29/172 &  $+14.1$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Metal exterior            & 39/162 &  $+13.8$ & $<$.001 & $<$.001~\textbf{*} &     0.98 \\
Silver                    & 52/149 &  $+12.8$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Cameras                   & 84/117 &  $+12.6$ & $<$.001 & $<$.001~\textbf{*} &     0.94 \\
Grey                      & 89/112 &   $+9.9$ &    .001 &    .003~\textbf{*} &     0.97 \\
Lights                    & 51/150 &   $+7.3$ &    .019 &    .036~\textbf{*} &     0.97 \\
Bipedal                   & 43/158 &   $+7.2$ &    .096 &               .144 &     1.00 \\
Mechanical face           & 26/175 &   $+6.6$ &    .102 &               .147 &     0.00 \\
Digital presentation      & 80/121 &   $+6.1$ &    .041 &               .072 &     0.95 \\
Industry                  & 135/66 &   $+4.7$ &    .216 &               .298 &     1.00 \\
Mechanical hair           & 11/189 &   $+4.6$ &    .443 &               .533 &     1.00 \\
Buttons                   & 17/184 &   $+4.2$ &    .352 &               .432 &     0.97 \\
Treads                    &  5/195 &   $+3.8$ &    .632 &               .708 &     1.00 \\
Screen face               & 60/141 &   $+3.8$ &    .221 &               .299 &     1.00 \\
\bottomrule
\end{tabular}
\end{table}
```

```latex
\begin{table}[t]
\centering
\setlength{\tabcolsep}{2pt}
\small
\caption{Binary robot features tested against the robomorphism score (Welch's $t$), 2 of 2, continued from Table~\ref{tab:features-binary-1}. $\kappa$ is Cohen's kappa between the two raters' final codings, after a review round in which disagreements were adjudicated against each robot's image; it describes the agreement of the labels used here rather than independent first-pass agreement. It covers all 201 robots for the features added in this work and only the 35 newly coded robots for those inherited from MUFaSAA, whose remaining rows have a single coder. ``n/a'' marks a feature with no variance, for which $\kappa$ is undefined; ``---'' marks a column that was not rater-coded.}
\label{tab:features-binary-2}
\begin{tabular}{p{0.30\columnwidth}rrrrr}
\toprule
Feature                   &    $n$ & $\Delta$ &     $p$ &         $p_{corr}$ & $\kappa$ \\
\midrule
Black                     & 90/111 &   $+3.2$ &    .288 &               .367 &     1.00 \\
Mechanical spline lips    &  7/194 &   $+1.7$ &    .851 &               .908 &      n/a \\
Does it ride on something & 84/117 &   $+1.5$ &    .629 &               .708 &     1.00 \\
Storage                   &  8/193 &   $+1.2$ &    .879 &               .922 &     1.00 \\
Pupils                    & 111/90 &   $+0.6$ &    .852 &               .908 &     1.00 \\
Symmetric embodiment      & 187/14 &   $+0.4$ &    .936 &               .950 &     1.00 \\
Static face               & 111/90 &   $+0.3$ &    .917 &               .946 &     1.00 \\
Blue                      & 33/168 &   $-0.2$ &    .968 &               .968 &     0.98 \\
Green                     &  9/192 &   $-4.7$ &    .611 &               .708 &     1.00 \\
Low shoulder-hip ratio    & 49/152 &   $-5.1$ &    .149 &               .211 &      n/a \\
Toy/doll/child            & 59/142 &   $-5.7$ &    .098 &               .144 &     1.00 \\
Mouth                     & 87/114 &   $-6.0$ &    .062 &               .105 &     1.00 \\
Quadruped                 & 11/190 &   $-6.5$ &    .288 &               .367 &     1.00 \\
Eyebrows                  & 45/156 &   $-7.1$ &    .092 &               .142 &     1.00 \\
Nose                      & 53/148 &   $-9.1$ &    .020 &    .037~\textbf{*} &     1.00 \\
Irises                    & 58/143 &  $-10.7$ &    .006 &    .011~\textbf{*} &     1.00 \\
Ears                      & 48/153 &  $-12.0$ &    .002 &    .004~\textbf{*} &     1.00 \\
Eyelids                   & 49/152 &  $-15.0$ & $<$.001 &    .001~\textbf{*} &     1.00 \\
Matte body                & 82/119 &  $-15.9$ & $<$.001 & $<$.001~\textbf{*} &     0.92 \\
Zoomorphic embodiment     & 44/157 &  $-17.2$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Cheeks/blush              & 32/169 &  $-17.5$ &    .001 &    .003~\textbf{*} &     1.00 \\
Lips                      & 27/174 &  $-20.5$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Eyelashes                 & 20/181 &  $-23.8$ & $<$.001 &    .002~\textbf{*} &      n/a \\
Rubber/silicone exterior  & 18/183 &  $-35.3$ & $<$.001 & $<$.001~\textbf{*} &     0.97 \\
Hair follicles            & 11/189 &  $-39.2$ & $<$.001 & $<$.001~\textbf{*} &      n/a \\
Furry                     &  8/192 &  $-47.8$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
\bottomrule
\end{tabular}
\end{table}
```

## Count and continuous features

```latex
\begin{table}[t]
\centering
\setlength{\tabcolsep}{3pt}
\caption{Count and continuous robot features tested against the robomorphism score (Spearman rank correlation). \textbf{*}~significant at Benjamini--Hochberg FDR $p_{corr} < 0.05$. $\kappa$ is Cohen's kappa between the two raters' final codings, after a review round in which disagreements were adjudicated against each robot's image; it describes the agreement of the labels used here rather than independent first-pass agreement. It covers all 201 robots for the features added in this work and only the 35 newly coded robots for those inherited from MUFaSAA, whose remaining rows have a single coder. ``n/a'' marks a feature with no variance, for which $\kappa$ is undefined; ``---'' marks a column that was not rater-coded.}
\label{tab:features-ordinal}
\begin{tabular}{p{0.30\columnwidth}rrrrr}
\toprule
Feature            & $n$ &  $\rho$ &     $p$ &         $p_{corr}$ & $\kappa$ \\
\midrule
\multicolumn{6}{l}{\emph{Counts}} \\
Number of grippers & 201 & $+0.45$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Number of arms     & 201 & $+0.45$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Number of wheels   & 201 & $+0.38$ & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Number of eyes     & 201 & $+0.12$ &    .083 &               .131 &     0.92 \\
Number of feet     & 201 & $+0.04$ &    .534 &               .631 &     1.00 \\
Number of legs     & 201 & $+0.01$ &    .845 &               .908 &     1.00 \\
\multicolumn{6}{l}{\emph{Continuous}} \\
Height             & 166 & $+0.47$ & $<$.001 & $<$.001~\textbf{*} &      --- \\
Weight             & 117 & $+0.40$ & $<$.001 & $<$.001~\textbf{*} &      --- \\
Year               & 166 & $-0.09$ &    .274 &               .364 &      --- \\
\bottomrule
\end{tabular}
\end{table}
```

## Categorical features

```latex
\begin{table}[t]
\centering
\setlength{\tabcolsep}{3pt}
\caption{Categorical robot features tested against the robomorphism score (Kruskal--Wallis across levels, so there is no signed effect size). The last two features have ordered levels, which Kruskal--Wallis treats as unordered; a test for trend would have more power against them. \textbf{*}~significant at Benjamini--Hochberg FDR $p_{corr} < 0.05$. $\kappa$ is Cohen's kappa between the two raters' final codings, after a review round in which disagreements were adjudicated against each robot's image; it describes the agreement of the labels used here rather than independent first-pass agreement. It covers all 201 robots for the features added in this work and only the 35 newly coded robots for those inherited from MUFaSAA, whose remaining rows have a single coder. ``n/a'' marks a feature with no variance, for which $\kappa$ is undefined; ``---'' marks a column that was not rater-coded.}
\label{tab:features-categorical}
\begin{tabular}{p{0.30\columnwidth}rrrrr}
\toprule
Feature               & $n$ &   $H$ &     $p$ &         $p_{corr}$ & $\kappa$ \\
\midrule
\multicolumn{6}{l}{\emph{Nominal levels}} \\
Most prominent color  & 182 & 43.83 & $<$.001 & $<$.001~\textbf{*} &     1.00 \\
Country of origin     & 154 & 16.25 &    .298 &               .373 &      --- \\
\multicolumn{6}{l}{\emph{Ordered levels}} \\
Eye placement         & 200 &  8.44 &    .077 &               .127 &     0.85 \\
Distance between eyes & 200 &  8.39 &    .078 &               .127 &     0.93 \\
\bottomrule
\end{tabular}
\end{table}
```
