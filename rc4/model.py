"""RC4 candidate. Every forecast reads state through the previous UTC date."""

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import skellam
from source import FIELDS

ROLES = ["ST", "W", "CAM", "CM", "DM", "FB", "CB", "GK", "UNK", "CLUB"]
CLUB = len(ROLES) - 1
# Finishing, creation, progression, possession, defence, keeping, delivery, discipline
WEIGHTS = (
    np.array(
        [
            [60, 15, 5, 5, 2, 0, 8, 5],
            [30, 25, 20, 7, 3, 0, 10, 5],
            [20, 35, 15, 12, 5, 0, 8, 5],
            [7, 18, 25, 25, 15, 0, 5, 5],
            [3, 7, 15, 25, 40, 0, 3, 7],
            [5, 12, 15, 10, 40, 0, 12, 6],
            [2, 2, 6, 12, 68, 0, 2, 8],
            [0, 1, 5, 5, 5, 75, 4, 5],
            [15, 15, 15, 15, 20, 5, 7, 8],
            [28, 12, 8, 12, 20, 10, 5, 5],
        ]
    )
    / 100
)
# Negative loadings reverse the sign of an adverse observation.
DOMAINS = [
    dict(goals=70, otherOnTarget=15, bigChanceMissed=-12, totalOffside=-3),
    dict(goalAssist=55, bigChanceCreated=25, otherKeyPass=20),
    dict(wonContest=55, successfulFinalThirdPasses=45),
    dict(passRate=45, possLostAll=-25, wasFouled=10, longRate=20),
    dict(
        totalTackle=17,
        interception=16,
        totalClearance=9,
        outfielderBlock=8,
        aerialRate=15,
        groundRate=15,
        errorLeadToGoal=-10,
        errorLeadToShot=-5,
        ownGoals=-5,
    ),
    dict(otherSaves=45, goalsConceded=-32, goodHighClaim=10, penaltySave=13),
    dict(accurateCross=40, penaltyWon=35, penaltyMiss=-25),
    dict(redCard=-40, yellowCard=-20, fouls=-10, penaltyConceded=-30),
]
METRICS = [k for domain in DOMAINS for k in domain]
LOAD = np.array([[domain.get(k, 0) for k in METRICS] for domain in DOMAINS]) / 100
BETA = WEIGHTS @ LOAD
RATE = np.array([k.endswith("Rate") for k in METRICS])
CONCEDED = METRICS.index("goalsConceded")
# Preserve the 60% striker finishing budget. Only its internal split changes.
ST = ROLES.index("ST")
for metric, points in dict(
    goals=85, otherOnTarget=8, bigChanceMissed=-5, totalOffside=-2
).items():
    BETA[ST, METRICS.index(metric)] = WEIGHTS[ST, 0] * points / 100
assert np.allclose(abs(BETA).sum(axis=1), 1)


def measurements(raw, exposure):
    """Numerators and opportunities. A zero denominator holds that rate."""
    m = dict(zip(FIELDS, raw.T))
    m["otherOnTarget"] = np.maximum(0, m["ontargetScoringAtt"] - m["goals"])
    m["otherKeyPass"] = np.maximum(0, m["totalAttAssist"] - m["goalAssist"])
    m["otherSaves"] = np.maximum(0, m["saves"] - m["penaltySave"])
    m["penaltyMiss"] = m["attPenMiss"] + m["attPenPost"]
    m["passRate"] = m["accuratePass"] - m["accurateLongBalls"]
    m["longRate"] = m["accurateLongBalls"]
    m["aerialRate"] = m["aerialWon"]
    m["groundRate"] = m["duelWon"] - m["aerialWon"]
    x = np.column_stack([m[k] for k in METRICS]).astype(float)
    n = np.broadcast_to(exposure[:, None], x.shape).copy()
    for k, den in [
        ("passRate", m["totalPass"] - m["totalLongBalls"]),
        ("longRate", m["totalLongBalls"]),
        ("aerialRate", m["aerialWon"] + m["aerialLost"]),
        ("groundRate", m["groundRate"] + m["duelLost"] - m["aerialLost"]),
    ]:
        n[:, METRICS.index(k)] = den
    valid = (n > 0) & np.isfinite(x) & (x >= 0) & (~RATE | (x <= n))
    return np.where(valid, x, 0), np.where(valid, n, 0)


def maturity(exposure):
    return 0.70 * np.clip((exposure - 90) / 30, 0, 1)


def fit_rho(samples):
    """Dixon-Coles low-score correlation, using only earlier forecasts."""
    if len(samples) < 100:
        return 0.0
    factors = np.asarray(samples)
    return minimize_scalar(
        lambda r: -np.log1p(factors * r).sum(), bounds=(-0.10, 0.10), method="bounded"
    ).x


def outcomes(home, away, rho):
    # Poisson goal difference, corrected at 0-0, 1-0, 0-1 and 1-1.
    correction = rho * home * away * np.exp(-home - away)
    win = skellam.sf(0, home, away) + correction
    draw = skellam.pmf(0, home, away) - 2 * correction
    return win, draw, 1 - win - draw


def ratio(x, n):
    return x / np.maximum(n, 1e-9)


def response(performance, expected, actual, goals, sides, exposure, prior_minutes):
    """Map form and fixture outcomes to fractions of the single-match cap."""
    n = len(goals)
    margin = goals - goals[np.arange(n) ^ 1]
    surprise = actual - expected
    # Players share the team's surprise but not the club's win/loss schedule.
    player = 0.85 * performance + 0.15 * surprise[sides]
    # Symmetric price discovery fades over the first 90 full appearances.
    discovery = 0.35 * np.clip(1 - prior_minutes / (90 * 90), 0, 1)
    q = player * (0.35 + 0.70 * player**2 + discovery * (1 - player**2))
    result = np.where(
        margin > 0,
        0.50 + 0.35 * (0.50 - expected),
        np.where(
            margin < 0, -0.70 + 0.35 * (0.50 - expected), 2.40 * (0.425 - expected)
        ),
    )
    # Preserve candidate 2's goal-margin increment inside the result component.
    result += np.sign(margin) * (6 / 65) * np.clip(abs(margin) - 1, 0, 2)
    result = np.clip(result, -1, 1)
    # Both inputs share the same bounds. No outcome override after blending.
    q[:n] = (result + performance[:n]) / 2
    return np.clip(q, -1, 1) * np.minimum(1, exposure), result


def damp(q, reference_micros, is_club):
    """Reduce further moves away from genesis, without changing expectations."""
    distance = np.log(reference_micros / 1_000_000_000)
    # Gradual extra resistance for high club references. Players have a
    # longer runway from debut followed by a smooth quadratic taper.
    club_up = 0.90 * np.maximum(0, distance - 0.55) + 4.0 * np.clip(
        distance - 1.35, 0, 0.37
    )
    player_up = 90 * np.maximum(0, distance - 1.50) ** 2
    # Let exceptional scores approach the full upside cap.
    up = np.where(is_club, club_up, player_up) * (1 - q**2)
    down = np.where(is_club, 3.0, 1.0) * np.maximum(0, -distance)
    return q / (1 + np.where(q > 0, up, down))


class Forecast:
    def __init__(self, size, leagues):
        self.last = np.full(size, -1)
        self.minutes = np.zeros(size)
        self.total, self.trials, self.form, self.recent, self.support = np.zeros(
            (5, size, len(METRICS))
        )
        # Home, away and neutral pools within each competition plus global role.
        self.pool = np.zeros((4, (leagues * 3 + 1) * len(ROLES), len(METRICS)))
        self.samples = []
        self.month = None
        self.rho = 0.0

    def miss(self, ids):
        self.form[ids] *= 0.95
        self.recent[ids] *= 0.95

    def evaluate(self, day, ids, roles, leagues, venue, sides, goals, minutes, raw):
        # First two rows per match are paired clubs, followed by participating players.
        clubs = len(goals)
        opp = sides ^ 1
        elapsed = np.maximum(day - self.last[ids], 0)[:, None]
        long = np.exp2(-elapsed / np.where(roles[:, None] == CLUB, 900, 720))
        short = np.exp2(-elapsed / 45)
        total, trials = self.total[ids] * long, self.trials[ids] * long
        form, recent = self.form[ids] * short, self.recent[ids] * short
        key = roles + (1 + leagues * 3 + venue) * len(ROLES)
        global_pool = self.pool[:, roles]
        local = self.pool[:, key]
        # Prior-only cohort fallback. Never fit the current match into its forecast.
        sums, den, second, support = np.where(local[3:4] >= 30, local, global_pool)
        base = ratio(sums, den)
        ready = (support >= 30) & (den > 0)
        share = maturity(self.support[ids])
        personal = ratio(total, trials)
        personal += 0.25 * np.minimum(1, recent / 5) * (ratio(form, recent) - personal)
        mean = base + share * (personal - base)
        # Opponent adjustment uses long-run goals for and against, shrunk by maturity.
        strength = np.clip(
            ratio(personal[:clubs], np.maximum(base[:clubs], 0.05)), 0.5, 1.8
        )
        strength = 1 + share[:clubs] * (strength - 1)
        attack = strength[opp, 0]
        defence = strength[opp, CONCEDED]
        mean[:, :3] *= defence[:, None] ** 0.5
        mean[:, CONCEDED] *= attack**0.5
        mean[:, METRICS.index("otherSaves")] *= attack**0.5
        mean[:, RATE] = np.clip(mean[:, RATE], 0, 1)
        home = np.arange(0, clubs, 2)
        away = home + 1
        # Fixed cold-start goal priors until the competition has prior observations.
        rates = np.where(
            ready[:clubs, 0],
            mean[:clubs, 0],
            np.choose(venue[:clubs], [1.45, 1.15, 1.30]),
        ).clip(0.15, 3.1)
        h, a = rates[home], rates[away]
        if day // 30 != self.month:
            self.month, self.rho = day // 30, fit_rho(self.samples)
        win, draw, loss = outcomes(h, a, self.rho)
        expected = np.column_stack((win + draw / 3, loss + draw / 3)).ravel()
        actual = np.where(goals > goals[np.arange(clubs) ^ 1], 1.0, 0.0)
        actual = np.where(goals == goals[np.arange(clubs) ^ 1], 1 / 3, actual)
        exposure = minutes / 90
        x, n = measurements(raw, exposure)
        # Poisson variance for counts, NB2 for overdispersion, binomial for rates.
        alpha = np.clip(
            (ratio(second, support) - base**2 - base) / np.maximum(base**2, 0.01), 0, 3
        )

        def surprise(mu):
            pred = mu * n
            var = np.where(RATE, pred * (1 - mu), pred + alpha * pred**2)
            return np.clip((x - pred) / np.sqrt(np.maximum(var, 0.09)), -3, 3)

        z = 0.65 * surprise(base) + 0.35 * surprise(mean)
        score = (np.where(ready & (n > 0), z, 0) * BETA[roles]).sum(axis=1)
        performance = np.clip(score / 1.65, -1, 1)
        quality, result = response(
            performance, expected, actual, goals, sides, exposure, self.minutes[ids]
        )
        # Commit only after the whole day's expectations have been evaluated.
        for i, j in zip(home, away):
            if goals[i] <= 1 and goals[j] <= 1:
                self.samples.append(
                    ((-rates[i] * rates[j], rates[i]), (rates[j], -1))[goals[i]][
                        goals[j]
                    ]
                )
        weight = np.where(n > 0, exposure[:, None], 0)
        for group in (roles, key):
            for bank, values in zip(
                self.pool, (x, n, ratio(x, n) ** 2 * weight, weight)
            ):
                np.add.at(bank, group, values)
        self.total[ids], self.trials[ids] = total + x, trials + n
        self.form[ids], self.recent[ids] = form + x, recent + n
        self.support[ids] += weight
        self.minutes[ids] += minutes
        self.last[ids] = day
        return quality, rates, expected, mean, ready, result, performance[:clubs]
