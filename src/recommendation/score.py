from dataclasses import dataclass


@dataclass(frozen=True)
class Rating:
    adjusted: float
    confidence: float
    score: float
    grade: str


def rate(n, p, baseline, k=200):
    if n <= 0 or k < 0 or not (0 <= p <= 1 and 0 <= baseline <= 1):
        raise ValueError('无效统计参数')
    adjusted = (n*p + k*baseline)/(n+k)
    score = round(min(100, max(0, 50+500*(adjusted-baseline))), 2)
    grade = next(g for t, g in [(90,'S+'), (85,'S'), (75,'A'), (65,'B'), (50,'C'), (0,'D')] if score >= t)
    return Rating(adjusted, n/(n+k), score, grade)


def preferred(options):
    """Compare distinct candidates by smoothed rate; abstain on ties or scarce data."""
    eligible = {aid: adjusted for aid, adjusted, games in options if games >= 3000}
    if len(eligible) < 2:
        return None
    first, second = sorted(eligible,key=eligible.get,reverse=True)[:2]
    return first if eligible[first]-eligible[second] >= .005 else None
