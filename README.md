# Mooshe Koor - Egyptian Rat Screw Simulator & Strategy Analyser

## Goal

Produce an **actionable strategy guide** for a human playing Egyptian Rat Screw (ERS).
We do this by simulating thousands of games, collecting data, and identifying patterns
that correlate with winning.

### Key questions we want to answer

- How much does initial special-card distribution (J/Q/K/A) affect win probability?
- How important is slap reaction time relative to card luck?
- Does the order in which won cards return to your deck create exploitable patterns?
- Are there game states where a player is statistically doomed or saved?
- What is the optimal slap aggression level given different reaction-time matchups?

## Game Rules

### Setup

- Standard 52-card deck, shuffled and split evenly (26 each) between two players (P1, P2).
- Players do not look at their cards. Cards are played blind from the top of the deck.

### Normal play

- Players alternate turns, each playing one card face-up onto a central pile.

### Winning the pile

There are two ways to win the pile:

#### 1. Slap (doubles)

If two cards of the **same rank** are played back-to-back, either player can slap the pile.
The faster player takes the entire pile and adds it to the bottom of their deck.

#### 2. Special card challenge

The special cards J, Q, K, A trigger a challenge when played:

| Card | Opponent must play |
|------|--------------------|
| J    | 1 card             |
| Q    | 2 cards            |
| K    | 3 cards            |
| A    | 4 cards            |

When a player plays a special card, their opponent must play the corresponding number
of cards in succession. If the opponent plays **only number cards (2-10)** during their
required plays, the challenger wins the pile.

If the opponent plays a **special card** during their required plays, the challenge
**reverses** - the original challenger must now respond to the new special card.

This chain continues until someone fails to play a special card within their required plays.

### Collecting the pile

When a player wins the pile (by slap or challenge), the entire pile goes to the **bottom**
of their deck in the order the cards were played (first card played is on top of the
collected stack, most recent card is last / deepest in deck).

### Winning the game

A player wins when they hold all 52 cards. Their opponent has run out of cards and cannot
play.

### Infinite game detection

Games are capped at a configurable maximum number of turns to detect infinite loops.

## Simulation Parameters

| Parameter              | Description                                           |
|------------------------|-------------------------------------------------------|
| `p1_reaction_range`    | (min_ms, max_ms) - P1's slap reaction time range      |
| `p2_reaction_range`    | (min_ms, max_ms) - P2's slap reaction time range      |
| `max_turns`            | Maximum turns before declaring a draw                  |
| `num_simulations`      | Number of games to simulate per configuration          |

Each slap event rolls a uniform random reaction time for each player within their range.
The faster roll wins the slap.

## Project Scope

### In scope

- Faithful game engine simulation
- Data collection: game length, win rates, card flow patterns
- Statistical analysis of special-card distribution vs outcomes
- Reaction-time sensitivity analysis
- Human-readable strategy recommendations

### Out of scope

- 3+ player variants
- Other slap rules (sandwiches, top-bottom, etc.) - may revisit later
- Real-time playable interface
- Modelling human fatigue or psychology

## Tech

- Python (uv project)
- Simulation engine + CLI runner
- Data analysis (likely pandas + matplotlib)
