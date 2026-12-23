"""Built-in aptitude questions, so timed practice works without the AI service.

Quantitative and logical questions are generated from templates with random
numbers and a computed answer; distractors are near misses of the answer.
Verbal questions come from a small fixed bank. Every question carries its key
and a one-line explanation, kept on the server until the test is submitted.

``generate(topic_key, rng, difficulty)`` returns
``{"question", "options": [{"id", "text"}], "answer", "explain"}`` or None when
the topic has no template (the caller then relies on authored questions).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction

IDS = "abcd"


def _fmt(v) -> str:
    if isinstance(v, Fraction):
        return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def _mcq(rng: random.Random, q: str, answer, distractors, explain: str, unit: str = "") -> dict:
    ans = _fmt(answer) + unit
    seen, opts = {ans}, [ans]
    for d in distractors:
        t = _fmt(d) + unit
        if t not in seen and len(opts) < 4:
            seen.add(t)
            opts.append(t)
    k = 1
    while len(opts) < 4:   # numeric fallback so there are always four options
        try:
            t = _fmt(answer + k * (1 if isinstance(answer, int) else 0.5)) + unit
        except TypeError:
            t = f"None of these ({k})"
        if t not in seen:
            seen.add(t)
            opts.append(t)
        k += 1
    rng.shuffle(opts)
    return {"question": q, "options": [{"id": IDS[i], "text": o} for i, o in enumerate(opts)],
            "answer": IDS[opts.index(ans)], "explain": explain}


def _near(rng: random.Random, v: int, spread: int = 3) -> list[int]:
    spread = max(spread, 3)
    out = set()
    for _ in range(100):
        d = rng.randint(1, spread) * rng.choice((-1, 1))
        if v + d > 0:
            out.add(v + d)
        if len(out) >= 5:
            break
    return list(out)


# ---------------------------------------------------------------- quantitative
def _percent(rng, hard):
    base = rng.choice([80, 120, 160, 240, 250, 320, 400, 450, 600, 750, 800])
    p = rng.choice([5, 10, 12, 15, 20, 25, 30, 35, 40, 45, 60, 75])
    if hard:
        up, down = rng.choice([(20, 20), (25, 20), (10, 10), (30, 10)])
        net = Fraction(100 + up, 100) * Fraction(100 - down, 100) * 100 - 100
        return _mcq(rng, f"A price rises by {up}% and then falls by {down}%. What is the net change in percent?",
                    net, [Fraction(up - down), net + 2, -net, net - 1],
                    f"Net = (1 + {up}/100)(1 - {down}/100) - 1 = {_fmt(net)}%.", "%")
    ans = Fraction(base * p, 100)
    return _mcq(rng, f"What is {p}% of {base}?", ans, [ans + 5, ans - 5, ans * 2, Fraction(base, p)],
                f"{p}% of {base} = {base} x {p} / 100 = {_fmt(ans)}.")


def _profit(rng, hard):
    cp = rng.choice([200, 250, 400, 500, 640, 800, 1000, 1200, 1500])
    p = rng.choice([10, 12, 15, 20, 25, 30, 40])
    if hard:
        sp = cp * (100 + p) // 100
        disc = rng.choice([10, 20, 25])
        mp = Fraction(sp * 100, 100 - disc)
        return _mcq(rng, f"An article costs Rs {cp}. The shop gives a {disc}% discount on the marked price and still makes a {p}% profit. What is the marked price?",
                    mp, [Fraction(sp), mp + 20, mp - 25, Fraction(cp * (100 + p + disc), 100)],
                    f"Selling price = {cp} x {100 + p}/100 = {sp}; marked price = {sp} x 100/{100 - disc} = {_fmt(mp)}.", "")
    sp = Fraction(cp * (100 + p), 100)
    return _mcq(rng, f"An article bought for Rs {cp} is sold at a profit of {p}%. What is the selling price in Rs?",
                sp, [sp + 10, sp - 10, Fraction(cp * (100 - p), 100), Fraction(cp + p)],
                f"SP = CP x (100 + profit%)/100 = {cp} x {100 + p}/100 = {_fmt(sp)}.")


def _interest(rng, hard):
    pr = rng.choice([1000, 2000, 5000, 8000, 10000])
    r = rng.choice([5, 8, 10, 12, 15, 20])
    t = rng.choice([2, 3]) if hard else rng.choice([2, 3, 4, 5])
    if hard:
        ci = Fraction(pr) * (Fraction(100 + r, 100) ** t) - pr
        si = Fraction(pr * r * t, 100)
        return _mcq(rng, f"What is the compound interest on Rs {pr} at {r}% a year for {t} years, compounded yearly (in Rs)?",
                    ci, [si, ci + 10, ci - 10, ci + pr // 100],
                    f"CI = P(1 + r/100)^t - P = {_fmt(ci)}.")
    si = Fraction(pr * r * t, 100)
    return _mcq(rng, f"What is the simple interest on Rs {pr} at {r}% a year for {t} years (in Rs)?",
                si, [si + 100, si - 50, Fraction(pr * r, 100), si * 2],
                f"SI = P x R x T / 100 = {pr} x {r} x {t} / 100 = {_fmt(si)}.")


def _ratio(rng, hard):
    a, b = rng.choice([(2, 3), (3, 5), (4, 7), (5, 3), (7, 9), (1, 4)])
    k = rng.randint(4, 30)
    total = (a + b) * k
    return _mcq(rng, f"Rs {total} is divided between A and B in the ratio {a}:{b}. How much does B get?",
                b * k, [a * k, b * k + k, total // 2, b * k - k],
                f"B's share = {total} x {b}/({a}+{b}) = {b * k}.")


def _average(rng, hard):
    n = rng.randint(5, 12)
    avg = rng.randint(20, 80)
    new = rng.randint(avg + 5, avg + 40)
    ans = Fraction(avg * n + new, n + 1)
    return _mcq(rng, f"The average of {n} numbers is {avg}. A number {new} is added. What is the new average?",
                ans, [Fraction(avg + new, 2), ans + 1, ans - 1, Fraction(avg * n + new, n)],
                f"New average = ({n} x {avg} + {new}) / {n + 1} = {_fmt(ans)}.")


def _mixture(rng, hard):
    c1, c2 = rng.choice([(20, 50), (10, 40), (30, 60), (25, 55)])
    target = rng.choice([x for x in range(c1 + 5, c2, 5)])
    ratio = Fraction(c2 - target, target - c1)
    r = lambda f: f"{f.numerator} : {f.denominator}"  # noqa: E731
    return _mcq(rng, f"In what ratio must a {c1}% solution be mixed with a {c2}% solution to get a {target}% solution?",
                r(ratio), [r(1 / ratio), r(ratio + 1), r(Fraction(c1, c2)), r(ratio * 2), r(ratio + 2)],
                f"Alligation: ({c2} - {target}) : ({target} - {c1}) = {r(ratio)}.")


def _work(rng, hard):
    a, b = rng.choice([(10, 15), (12, 24), (20, 30), (6, 12), (15, 10), (18, 9), (12, 4)])
    ans = Fraction(a * b, a + b)
    if hard:
        c = rng.choice([20, 30, 60])
        ans = 1 / (Fraction(1, a) + Fraction(1, b) + Fraction(1, c))
        return _mcq(rng, f"A, B and C can finish a job alone in {a}, {b} and {c} days. In how many days will they finish it together?",
                    ans, [Fraction(a + b + c, 3), ans + 1, ans * 2, Fraction(a * b, a + b)],
                    f"Together per day: 1/{a} + 1/{b} + 1/{c}; days = {_fmt(ans)}.", " days")
    return _mcq(rng, f"A can finish a job in {a} days and B in {b} days. In how many days will they finish it working together?",
                ans, [Fraction(a + b, 2), ans + 1, ans + 2, Fraction(abs(a - b))],
                f"Days = ab/(a + b) = {a} x {b}/{a + b} = {_fmt(ans)}.", " days")


def _pipes(rng, hard):
    a, b = rng.choice([(10, 15), (12, 18), (20, 30), (6, 9)])
    e = rng.choice([x for x in (20, 30, 36, 45, 60) if x > a])
    ans = 1 / (Fraction(1, a) + Fraction(1, b) - Fraction(1, e))
    return _mcq(rng, f"Pipes A and B fill a tank in {a} and {b} hours; pipe C empties it in {e} hours. With all three open, how long to fill the tank?",
                ans, [Fraction(a * b, a + b), ans + 1, ans - Fraction(1, 2), ans * 2],
                f"Net rate = 1/{a} + 1/{b} - 1/{e}; time = {_fmt(ans)} hours.", " hours")


def _speed(rng, hard):
    if hard:
        s1, s2 = rng.choice([(40, 60), (30, 50), (60, 90), (20, 30)])
        ans = Fraction(2 * s1 * s2, s1 + s2)
        return _mcq(rng, f"A car goes to a town at {s1} km/h and returns at {s2} km/h. What is its average speed for the round trip?",
                    ans, [Fraction(s1 + s2, 2), ans + 2, ans - 2, Fraction(s1 * s2, s1 + s2)],
                    f"Average speed = 2ab/(a + b) = {_fmt(ans)} km/h.", " km/h")
    v = rng.choice([36, 54, 72, 90, 108])
    t = rng.choice([5, 10, 15, 20])
    ans = v * 5 // 18 * t
    return _mcq(rng, f"A train running at {v} km/h crosses a pole in {t} seconds. What is the length of the train in metres?",
                ans, [v * t, ans + 10, ans - 10, ans * 2],
                f"{v} km/h = {v * 5 // 18} m/s; length = {v * 5 // 18} x {t} = {ans} m.", " m")


def _boats(rng, hard):
    b, s = rng.choice([(10, 2), (12, 3), (15, 5), (8, 2), (20, 4)])
    d = (b - s) * (b + s) * rng.choice([1, 2])
    ans = Fraction(d, b + s) + Fraction(d, b - s)
    return _mcq(rng, f"A boat goes {b} km/h in still water; the stream flows at {s} km/h. How long does a {d} km trip downstream and back take?",
                ans, [Fraction(2 * d, b), ans + 1, ans - 1, Fraction(d, b + s)],
                f"Time = {d}/{b + s} + {d}/{b - s} = {_fmt(ans)} hours.", " hours")


def _pnc(rng, hard):
    n = rng.randint(5, 9)
    r = rng.randint(2, 4)
    if hard:
        ans = math.perm(n, r)
        return _mcq(rng, f"In how many ways can {r} prizes (first, second, ...) be given to {r} of {n} students?",
                    ans, [math.comb(n, r), n ** r, ans // 2, ans + n],
                    f"Order matters: {n}P{r} = {ans}.")
    ans = math.comb(n, r)
    return _mcq(rng, f"In how many ways can a team of {r} be chosen from {n} people?",
                ans, [math.perm(n, r), ans + n, ans - 1, n * r],
                f"Order does not matter: {n}C{r} = {ans}.")


def _probability(rng, hard):
    if hard:
        r, b = rng.randint(3, 7), rng.randint(2, 6)
        ans = Fraction(math.comb(r, 2), math.comb(r + b, 2))
        return _mcq(rng, f"A bag has {r} red and {b} blue balls. Two are drawn at random. What is the probability both are red?",
                    ans, [Fraction(r, r + b), Fraction(r, r + b) ** 2, ans * 2, 1 - ans],
                    f"P = {r}C2 / {r + b}C2 = {_fmt(ans)}.")
    target = rng.randint(4, 10)
    ways = sum(1 for i in range(1, 7) for j in range(1, 7) if i + j == target)
    ans = Fraction(ways, 36)
    return _mcq(rng, f"Two dice are thrown. What is the probability that the sum is {target}?",
                ans, [Fraction(ways + 1, 36), Fraction(1, 6), Fraction(ways, 12), Fraction(1, target)],
                f"{ways} of the 36 outcomes give {target}: {_fmt(ans)}.")


def _mensuration(rng, hard):
    if hard:
        r = rng.choice([7, 14, 21])
        h = rng.choice([10, 12, 15])
        ans = Fraction(22, 7) * r * r * h
        return _mcq(rng, f"What is the volume of a cylinder with radius {r} cm and height {h} cm (use pi = 22/7)?",
                    ans, [Fraction(22, 7) * 2 * r * h, ans / 2, ans + 22, Fraction(22, 7) * r * h],
                    f"V = pi r^2 h = 22/7 x {r}^2 x {h} = {_fmt(ans)}.", " cm³")
    ln, w = rng.randint(5, 30), rng.randint(3, 20)
    return _mcq(rng, f"A rectangle is {ln} m long and {w} m wide. What is its perimeter?",
                2 * (ln + w), [ln * w, ln + w, 2 * ln + w, 2 * (ln + w) + 2],
                f"Perimeter = 2(l + w) = {2 * (ln + w)} m.", " m")


def _numsys(rng, hard):
    if hard:
        b = rng.choice([2, 3, 7, 8, 9])
        e = rng.randint(21, 99)
        cyc = [pow(b, k, 10) for k in range(1, 5)]
        ans = cyc[(e - 1) % 4]
        return _mcq(rng, f"What is the unit digit of {b}^{e}?", ans, [d for d in range(10) if d != ans][:5],
                    f"Unit digits of {b}^n repeat every 4: {cyc}; {e} mod 4 picks {ans}.")
    n = rng.randint(100, 999)
    d = rng.choice([3, 4, 7, 9, 11])
    ans = n % d
    return _mcq(rng, f"What is the remainder when {n} is divided by {d}?", ans,
                [x for x in range(d) if x != ans][:5] + [d], f"{n} = {d} x {n // d} + {ans}.")


def _hcf(rng, hard):
    g = rng.choice([4, 6, 8, 9, 12, 15])
    a, b = g * rng.choice([2, 3, 5]), g * rng.choice([7, 11, 13])
    if hard:
        lcm = a * b // math.gcd(a, b)
        return _mcq(rng, f"What is the LCM of {a} and {b}?", lcm, [a * b, math.gcd(a, b), lcm // 2, lcm + g],
                    f"LCM = {a} x {b} / HCF({math.gcd(a, b)}) = {lcm}.")
    h = math.gcd(a, b)
    return _mcq(rng, f"What is the HCF of {a} and {b}?", h, [h * 2, h // 2 or 1, h + 1, a * b // h],
                f"Common factors of {a} and {b}: the highest is {h}.")


def _di(rng, hard):
    vals = [rng.randint(20, 90) * 10 for _ in range(4)]
    years = ["2021", "2022", "2023", "2024"]
    table = ", ".join(f"{y}: {v}" for y, v in zip(years, vals))
    i = rng.randint(1, 3)
    ch = Fraction(vals[i] - vals[i - 1], vals[i - 1]) * 100
    ch = Fraction(round(float(ch) * 10), 10)
    return _mcq(rng, f"Sales (units) were {table}. By what percent did sales change from {years[i - 1]} to {years[i]}? (one decimal)",
                float(ch), [float(-ch), float(ch) + 5, float(ch) - 3.5, float(ch) * 2],
                f"Change = ({vals[i]} - {vals[i - 1]}) / {vals[i - 1]} x 100 = {float(ch)}%.", "%")


# ---------------------------------------------------------------- logical
def _series(rng, hard):
    kind = rng.choice(["ap", "gp", "sq", "diff"]) if hard else rng.choice(["ap", "gp"])
    a = rng.randint(2, 9)
    if kind == "ap":
        d = rng.randint(3, 12)
        seq = [a + d * i for i in range(6)]
        why = f"Add {d} each time."
    elif kind == "gp":
        r = rng.choice([2, 3])
        seq = [a * r ** i for i in range(6)]
        why = f"Multiply by {r} each time."
    elif kind == "sq":
        seq = [(a + i) ** 2 + 1 for i in range(6)]
        why = "Each term is n^2 + 1 for consecutive n."
    else:
        seq, d = [a], rng.randint(1, 3)
        for i in range(5):
            seq.append(seq[-1] + d * (i + 1))
        why = f"The differences grow by {d}."
    ans = seq[-1]
    return _mcq(rng, "What comes next: " + ", ".join(map(str, seq[:-1])) + ", ?",
                ans, _near(rng, ans, max(2, ans // 10)), why)


def _coding(rng, hard):
    words = ["CODE", "MIND", "PLAN", "TEAM", "JAVA", "DATA", "LOGIC", "BRAIN", "SMART", "CLOUD"]
    w, k = rng.choice(words), rng.randint(1, 4)
    w2 = rng.choice([x for x in words if x != w])
    enc = lambda s: "".join(chr((ord(ch) - 65 + k) % 26 + 65) for ch in s)  # noqa: E731
    ans = enc(w2)
    wrong = ["".join(chr((ord(ch) - 65 + k + j) % 26 + 65) for ch in w2) for j in (1, -1, 2)] + [w2[::-1]]
    return _mcq(rng, f"If {w} is written as {enc(w)}, how is {w2} written?", ans, wrong,
                f"Each letter moves {k} places forward.")


def _direction(rng, hard):
    a, b = rng.randint(3, 12), rng.randint(3, 12)
    ans = Fraction(round(math.hypot(a, b) * 100), 100) if hard else a + b
    if hard:
        a, b = rng.choice([(3, 4), (6, 8), (5, 12), (9, 12), (8, 15)])
        ans = int(math.hypot(a, b))
        return _mcq(rng, f"Ravi walks {a} km north and then {b} km east. How far is he from the start?",
                    ans, [a + b, abs(a - b), ans + 1, ans - 1], f"Distance = sqrt({a}^2 + {b}^2) = {ans} km.", " km")
    return _mcq(rng, f"Asha walks {a} km east, turns left and walks {b} km. In which direction is she from the start, and how far did she walk in all?",
                f"North-east, {ans} km", [f"North-west, {ans} km", f"South-east, {ans} km", f"North-east, {abs(a - b)} km"],
                "Left from east is north, so she ends north-east; total walked is the sum.")


def _clock(rng, hard):
    h, m = rng.randint(1, 11), rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
    angle = abs(30 * h - Fraction(11, 2) * m)
    angle = min(angle, 360 - angle)
    return _mcq(rng, f"What is the angle between the hour and minute hands at {h}:{m:02d}?",
                angle, [angle + 5, abs(30 * h - 6 * m) % 360, angle + 15, 360 - angle], f"Angle = |30H - 5.5M| = {_fmt(angle)} degrees.", "°")


def _ranking(rng, hard):
    n = rng.randint(20, 60)
    top = rng.randint(2, n - 2)
    ans = n - top + 1
    return _mcq(rng, f"In a row of {n} students, Meena is {top}th from the left. What is her position from the right?",
                ans, [n - top, ans + 1, top, n - top + 2], f"Position from right = {n} - {top} + 1 = {ans}.")


def _calendar(rng, hard):
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    d = rng.randrange(7)
    add = rng.randint(20, 200)
    ans = days[(d + add) % 7]
    return _mcq(rng, f"Today is {days[d]}. What day will it be after {add} days?", ans,
                [days[(d + add + k) % 7] for k in (1, 2, -1, 3)], f"{add} mod 7 = {add % 7}; move {add % 7} days on.")


def _blood(rng, hard):
    rel = [
        ("Pointing to a man, Anu says, \"He is the son of my grandfather's only son.\" How is the man related to Anu?",
         "Brother", ["Cousin", "Uncle", "Father"], "Her grandfather's only son is her father; his son is her brother."),
        ("A is B's sister. C is B's mother. D is C's father. How is A related to D?",
         "Granddaughter", ["Daughter", "Grandmother", "Niece"], "D is the father of A's mother."),
        ("P is the father of Q. Q is the sister of R. S is R's son. How is P related to S?",
         "Grandfather", ["Father", "Uncle", "Brother"], "P is the father of S's parent R."),
        ("Introducing a woman, Kiran says, \"Her mother is the only daughter of my mother.\" How is Kiran related to the woman?",
         "Maternal uncle", ["Father", "Brother", "Grandfather"], "The only daughter of Kiran's mother is Kiran's sister, the woman's mother."),
    ]
    q, a, d, e = rng.choice(rel)
    return _mcq(rng, q, a, d, e)


def _syllogism(rng, hard):
    a, b, c = rng.sample(["cats", "pens", "books", "birds", "cars", "trees", "chairs", "doors"], 3)
    return _mcq(rng, f"All {a} are {b}. All {b} are {c}. Which conclusion follows?",
                f"All {a} are {c}", [f"All {c} are {a}", f"No {a} are {c}", f"Some {c} are not {b}"],
                "If every a is b and every b is c, every a is c; the reverse does not follow.")


# ---------------------------------------------------------------- verbal bank
VERBAL = {
    "sentence-correction": [
        ("Choose the correct sentence.", "Each of the students has submitted the form.",
         ["Each of the students have submitted the form.", "Each of the student has submitted the form.", "Each of the students are submitting the form."],
         "'Each' is singular, so it takes 'has'."),
        ("Choose the correct sentence.", "Neither the manager nor the clerks were present.",
         ["Neither the manager nor the clerks was present.", "Neither the manager or the clerks were present.", "Neither of the manager nor the clerks were present."],
         "With neither/nor the verb agrees with the nearer subject, 'clerks'."),
        ("Choose the correct sentence.", "She has been working here since 2019.",
         ["She is working here since 2019.", "She has been working here for 2019.", "She works here since 2019."],
         "'Since' with a point in time takes the present perfect continuous."),
        ("Choose the correct sentence.", "I look forward to meeting you.",
         ["I look forward to meet you.", "I am looking forward to meet you.", "I look forward for meeting you."],
         "'Look forward to' is followed by the -ing form."),
    ],
    "error-spotting": [
        ("Find the part with the error: (a) The team / (b) have won / (c) every match / (d) this season.", "(b) have won",
         ["(a) The team", "(c) every match", "(d) this season"], "'The team' as one unit takes 'has won'."),
        ("Find the part with the error: (a) He did not / (b) knew the answer / (c) to the question / (d) asked.", "(b) knew the answer",
         ["(a) He did not", "(c) to the question", "(d) asked"], "After 'did not' use the base form 'know'."),
        ("Find the part with the error: (a) One of my friend / (b) lives / (c) in Hyderabad / (d) now.", "(a) One of my friend",
         ["(b) lives", "(c) in Hyderabad", "(d) now"], "'One of' takes a plural noun: 'friends'."),
    ],
    "synonyms-and-antonyms": [
        ("Choose the word closest in meaning to DILIGENT.", "Hard-working", ["Lazy", "Careless", "Clever"], "Diligent means careful and hard-working."),
        ("Choose the word opposite in meaning to SCARCE.", "Plentiful", ["Rare", "Limited", "Small"], "Scarce means in short supply."),
        ("Choose the word closest in meaning to CANDID.", "Frank", ["Secretive", "Sweet", "Careful"], "Candid means open and honest."),
        ("Choose the word opposite in meaning to TRANSPARENT.", "Opaque", ["Clear", "Obvious", "Thin"], "Transparent means see-through."),
    ],
    "fill-in-the-blanks": [
        ("The meeting was ___ because the manager was ill.", "postponed", ["preponed", "posted", "proposed"], "Postponed means moved to a later time."),
        ("She is good ___ solving puzzles.", "at", ["in", "on", "for"], "We say 'good at' a skill."),
        ("The data ___ been verified by the team.", "has", ["have", "is", "are"], "In business writing 'data' is usually treated as singular."),
    ],
    "active-and-passive-voice": [
        ("Change to passive: The committee approved the plan.", "The plan was approved by the committee.",
         ["The plan is approved by the committee.", "The plan had approved the committee.", "The committee was approved by the plan."],
         "Past simple active becomes 'was + past participle'."),
        ("Change to passive: They are building a new lab.", "A new lab is being built by them.",
         ["A new lab is built by them.", "A new lab was being built by them.", "A new lab has been built by them."],
         "Present continuous becomes 'is being + past participle'."),
    ],
    "idioms-and-phrases": [
        ("What does 'break the ice' mean?", "Start a conversation in an awkward situation",
         ["Break something by mistake", "Stop a friendship", "Cool down a drink"], "To break the ice is to ease the first tension."),
        ("What does 'a blessing in disguise' mean?", "Something good that seemed bad at first",
         ["A secret gift", "A hidden danger", "A religious event"], "It looks unlucky but turns out well."),
    ],
    "reading-comprehension": [
        ("Passage: \"Remote work grew quickly after 2020. Companies saved on office costs, but many found that new hires learned more slowly without "
         "colleagues nearby. Several firms now ask staff to come in two or three days a week.\" What is the main problem the passage gives with remote work?",
         "New hires learned more slowly", ["Office costs went up", "Staff refused to work", "Companies closed offices"],
         "The passage says new hires learned more slowly without colleagues nearby."),
        ("Passage: \"Remote work grew quickly after 2020. Companies saved on office costs, but many found that new hires learned more slowly without "
         "colleagues nearby. Several firms now ask staff to come in two or three days a week.\" What are several firms doing now?",
         "Asking staff to come in part of the week", ["Ending remote work fully", "Closing all offices", "Hiring only remote staff"],
         "They ask staff to come in two or three days a week."),
    ],
}


QUANT = {
    "percentages": _percent, "profit-and-loss": _profit, "simple-and-compound-interest": _interest,
    "ratio-and-proportion": _ratio, "averages": _average, "mixtures-and-alligations": _mixture,
    "time-and-work": _work, "pipes-and-cisterns": _pipes, "time-speed-and-distance": _speed,
    "boats-and-streams": _boats, "permutations-and-combinations": _pnc, "probability": _probability,
    "mensuration": _mensuration, "number-system": _numsys, "hcf-and-lcm": _hcf, "data-interpretation": _di,
}
LOGICAL = {
    "number-series": _series, "coding-decoding": _coding, "direction-sense": _direction,
    "clocks-and-calendars": lambda rng, hard: (_clock if rng.random() < 0.5 else _calendar)(rng, hard),
    "ranking-and-order": _ranking, "blood-relations": _blood, "syllogisms": _syllogism,
}


def has_template(topic_key: str) -> bool:
    return topic_key in QUANT or topic_key in LOGICAL or topic_key in VERBAL


def generate(topic_key: str, rng: random.Random, difficulty: str = "medium") -> dict | None:
    hard = difficulty == "hard" or (difficulty == "medium" and rng.random() < 0.3)
    fn = QUANT.get(topic_key) or LOGICAL.get(topic_key)
    if fn:
        return fn(rng, hard)
    bank = VERBAL.get(topic_key)
    if bank:
        q, a, d, e = rng.choice(bank)
        return _mcq(rng, q, a, d, e)
    return None


def template_topics() -> list[str]:
    return list(QUANT) + list(LOGICAL) + list(VERBAL)
