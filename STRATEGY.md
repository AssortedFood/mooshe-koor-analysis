# Egyptian Rat Screw — Strategy Cheat Sheet

Based on 10,000-game simulations across all major strategy and reaction-speed matchups.

## The Two Techniques That Matter

### 1. Anticipatory Slapping (cond_risk)

**When any face card (J, Q, K, A) hits the pile, get ready to slap.**

Don't wait to see the next card. Hover your hand, tense up, and slap the instant the next card lands. If it's a double, you win it — your reaction time drops from ~250ms to ~30ms because you already decided to slap before the card appeared.

The cost: occasionally you'll slap too early on a non-double and burn a card. This happens roughly 3-4 times per game and costs you 3-4 cards total. A single pile win is worth 5-15 cards, so the math is overwhelmingly in your favour.

### 2. Pair Memory

**When someone collects a pile, scan it for adjacent same-rank number cards (2-10).**

If you see two 7s next to each other going into someone's deck, remember it. Later, when that player is responding to a challenge (Q/K/A) and plays a 7, the next card is likely another 7 — a double. You're already primed.

What NOT to bother remembering:
- Special card pairs (J-J, Q-Q, K-K, A-A) — they can never produce doubles because playing a special card always redirects play to the other player.
- More than ~5 pairs (10 cards of memory) — observations go stale quickly and there's no benefit past this.

## How They Combine

Use **both techniques simultaneously**. They cover different situations:

| Technique | What it catches | When it fires |
|-----------|----------------|---------------|
| Anticipatory slapping | Any double after a face card | Normal play and challenges |
| Pair memory | Same-player doubles during challenges | Challenge responses only |

Combined, they give you primed reaction on ~5-6 slaps per game instead of 0.

## Matchup Guide

### You have equal reactions to your opponent

| Your strategy | Their strategy | Your win rate |
|---------------|---------------|---------------|
| Nothing (reactive only) | Nothing | 50% |
| Pair memory only | Nothing | 65% |
| Anticipatory slap only | Nothing | 91% |
| Anticipatory + memory | Nothing | **94%** |
| Anticipatory + memory | Pair memory only | **85%** |
| Anticipatory + memory | Anticipatory (no memory) | **69%** |
| Anticipatory + memory | Anticipatory + memory | 50% (mirror) |

### You are slower than your opponent (~50ms gap)

Your reactions: 200-300ms. Theirs: 150-250ms.

| Your strategy | Their strategy | Your win rate |
|---------------|---------------|---------------|
| Nothing | Nothing | 11% |
| Pair memory only | Nothing | 24% |
| Anticipatory + memory | Nothing | **93%** |
| Anticipatory (no memory) | Nothing | 82% |

**Key finding: anticipatory slapping completely overcomes a 50ms reaction disadvantage.** You go from 11% to 93%. Pair memory alone (24%) is not enough — the opponent's raw speed wins most slaps.

### You are faster than your opponent (~50ms gap)

Your reactions: 200-300ms. Theirs: 250-350ms.

| Your strategy | Their strategy | Your win rate |
|---------------|---------------|---------------|
| Nothing | Nothing | 89% |
| Anticipatory + memory | Nothing | **96%** |

You're already dominant. Strategy adds marginal gains. Focus on not making mistakes.

## Execution Guide

### At the table

1. **Default state:** Relaxed. Hand resting near the pile but not hovering.

2. **Face card appears (J, Q, K, A):** Immediately tense up. Hand moves to hover position. You are now in anticipatory mode.

3. **Next card lands while anticipating:** Slap instantly. Don't read the card first — just slap. If it was a double, you win the pile with near-instant reaction. If not, you lose your top card. This is a good trade.

4. **Pile gets collected by anyone:** Quickly scan the pile as it's picked up. Look for back-to-back number cards of the same rank (two 5s, two 9s, etc.). Remember up to 5 of these. Note which player took them.

5. **During a challenge response:** If the responding player plays a card matching a pair you remembered from their deck, get ready — the next card might match too.

### What to track mentally

Keep a short mental list (no more than 5 entries):

```
"P2 has double 3s"
"P1 has double 7s"
"P2 has double 10s"
```

When the list is full and you see a new pair, drop the oldest entry. Don't try to track positions or counts — just "player X has adjacent Rs somewhere in their deck."

### Priority order

If you can only do one thing:
1. **Anticipatory slapping** (by far the biggest edge — turns 11% into 93% against faster opponents)
2. **Pair memory** (meaningful but smaller — turns 50% into 65%)

If you can do both, do both. They stack to ~94% against an unaware opponent.

## Which Face Cards to Anticipate

Anticipate after **all of them** (J, Q, K, A). Here's why:

| Trigger set | vs reactive | vs "all" (head-to-head) |
|-------------|-------------|------------------------|
| J/Q only | 89.1% | loses 31.4% |
| K/A only | 79.8% | loses 17.4% |
| **J/Q/K/A** | **94.1%** | — |

J/Q triggers are individually more valuable than K/A. After a J, the opponent plays only 1 card — the pile is small and a cross-player J-J double is relatively likely. After an A, 4 response cards spread things out. But combining all triggers gives the most total opportunities and wins overwhelmingly.

## What Doesn't Work

- **Remembering special card pairs (J/Q/K/A):** They can never form doubles. Wastes mental capacity.
- **Pile concession (letting opponent win junk piles):** Tested at 47% win rate — worse than doing nothing. Fewer cards = fewer chances to play face cards and survive challenges.
- **Fast card placement:** Equal penalty to both players. Doesn't change the outcome unless you have asymmetric physical setup (which you can't control).
- **Memory beyond 5 pairs:** Diminishing returns. Capacity 10 (5 pairs) vs capacity 20 (10 pairs) showed no difference (65.1% vs 65.1%).
