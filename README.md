# Say This Instead autopilot

Posts work and money "what to say" scripts to @saythis.instead on TikTok, Instagram and Facebook at 7:30am, 12:15pm and 8pm Central.

- `data/queue.json`: the hand-written first posts, each with its own pictures in `engine/scenes/posts/`.
- `engine/generate.py`: writes new posts with the Claude API when the queue runs out (sales posts follow NEPQ).
- `config.json`: times, warm-up ramp, account IDs, launch date. Nothing posts before `launch_date`.
- `python engine/assign_slots.py YYYY-MM-DD` sets the launch date and gives every queued post a slot.
- Push `data/check.json` to refresh post statuses (`data/status-check.json`) and the Blotato account list (`data/facebook-accounts.json`).

Secrets: BLOTATO_API_KEY, ELEVENLABS_API_KEY, ANTHROPIC_API_KEY.

## Wide-net hook reels (Jacob, Dec 26, format "v4h"; NEW reels only)
Goal: reach beyond people asking for a raise or job-hunting. The first 3 to 6 seconds hook anyone scrolling (renters, friends, couples, coworkers, buyers) with a high-stakes visual pattern interrupt and a curiosity gap; the payoff is the exact yellow-highlighted script. Two experiment reels a week; every other reel stays on the core v4 schedule. Queued posts stay untouched. Renderer: engine/reel_hook.py (same brand, red strike, highlighter, Brian, background motion, recap with save/send; 15 to 22 s).

Hook rules for seconds 0 to 6 (Jacob, Dec 28: these apply to EVERY new reel, core v4 reels included, and to every Trial Reel hook variant; the 6 concepts rotate in the 2 weekly experiment reels):
1. Immediate emotional reaction plus an open curiosity gap. Never show or say the better line in the first 6 seconds (reel_hook.check and render enforce it).
2. The DUH test: if a viewer could say "duh" after the opening line, rewrite it with real money, social or career stakes.
3. Start mid-action at 0.0 s, no setup, no static cover intro. The prop or graphic explains; one crisp line a 6th grader reads in 1 second.
4. The key number or stakes word is REDPEN #E0453A or HIGHLIGHT #FFC83D in the first 2 seconds.
5. SAFE ZONE: hook text stays out of the top 13% (y < 250), the bottom 25% (y > 1440) and the right edge (x > 900). reel_v4 and reel_hook keep reel text inside it and report an error if hook text leaves it.

The 6 concepts (rotate, 2 experiment reels a week):
1. Money leaving the frame: on INK a PAPER price tag "$4,000" slides off screen while "Sure, that works." sits in STRIKE_GRAY, then the red strike with the marker scratch. On screen: "This sentence just cost $4,000." (bills, contractor quotes, salary). Built: concept "price_tag".
2. Reply-All disaster (REPLY ALL): email card, cursor clicks SEND on "Per my last email, as I've said before...", red SENT stamp slams down, then the red strike. On screen: "Sent to 43 people."
3. Combo Method: a PAPER envelope labeled "I QUIT" on top of a lit birthday cake. On screen: "She quit at her own birthday dinner." Cut to the text that triggered it: "Can you cover Saturday again?" Strike the weak reply, highlight the boundary script.
4. Everyday money (MONEY TALKS): split restaurant bill on PAPER, two amounts, pen hovering. On screen: "Your friend says: you had the steak." Strike "Oh, uh, yeah, whatever", highlight the calm script.
5. Future pacing: text bubble from LANDLORD "Rent is going up $200." with an empty reply box and a blinking cursor. On screen: "What you type next decides the next 12 months." Highlight the better reply at the end. Built: concept "landlord_text".
6. Option A, B or C: boss line in DM Serif "Can you take on this extra project?" with chips "A: Sure!" / "B: I'm swamped." / "C: ???". On screen: "Which reply gets you paid?" Reveal C in yellow highlight at the end.

Review gate: drafts for concepts 1 and 5 (data/hook_drafts.json) go to Jacob first. Nothing in rotation until "hook_greenlit": true (set only by the chat session after Jacob's OK). Concepts 2, 3, 4 and 6 get their own scene code in reel_hook.py when the rotation reaches them.
Measurement: the Monday review tracks 3-second hold, 6-second retention, saves and sends per reach, and follows per 1,000 views for hook reels against core v4 reels.
Standing rules: no comment-keyword CTAs (save and send only), no em dashes, ask before any paid tool or credit purchase, every number is a stated scenario (never a claimed real result).
