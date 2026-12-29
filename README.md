# Horse racing analysis

Horse racing data and statistics from your own terminal: which racehorses beat the best company, whose sons and daughters win most, how much runs in the family, and whether a horse is better fresh or soon after its last race. Each answer has luck taken out, or says how much of it could be luck.

```bash
pip install git+https://github.com/APIHorseRacing/horse-racing-analysis
horse-racing-analysis ratings --region HK --file hongkong.jsonl
horse-racing-analysis sires "Frankel"
```

| Command | What it answers |
|---|---|
| [`ratings`](#ratings) | Which are the best horses running now, by which horses they beat? |
| [`sires`](#sires) | Which sires' runners win most, and which take to soft ground or a longer trip? |
| [`families`](#families) | Do the brothers and sisters of good racehorses win too? |
| [`days`](#days-between-races) | How many days between races suit a horse? |

The figures come from the [Horse Racing API](https://apihorseracing.com), with results from Britain, Ireland, Hong Kong and many other countries. The tool is plain Python with nothing to install beside it, and every study works on your own records too.

[Website](https://apihorseracing.com) · [Documentation](https://apihorseracing.com/documentation) · [Get a key](https://apihorseracing.com) · [Plans](https://apihorseracing.com/pricing) · [Support](https://apihorseracing.com/support)

## Contents

- [Quick start](#quick-start)
- [Ratings](#ratings)
- [Sires](#sires)
- [Families](#families)
- [Days between races](#days-between-races)
- [Choices](#choices)
- [How luck is taken out](#how-luck-is-taken-out)
- [Use it in your own code](#use-it-in-your-own-code)
- [The API calls it makes](#the-api-calls-it-makes)
- [Questions](#questions)

## Quick start

1. Get a [key](https://apihorseracing.com), and set it as `HORSE_RACING_API_KEY`, or paste it when asked. It is not kept. `ratings` and `days` need a [plan with the archive](https://apihorseracing.com/pricing), and `sires` and `families` the Analyst plan.
2. Ask one of the four, and keep what was read in a file:

```bash
horse-racing-analysis sires --by going --file sires.jsonl
```

3. Ask again as often as you like. With a file there is no second call:

```bash
horse-racing-analysis sires --file sires.jsonl --show 50
```

Every command has `--help`. Python 3.9 or newer.

## Ratings

```bash
horse-racing-analysis ratings --region HK --from 2023-01-01 --file hongkong.jsonl
horse-racing-analysis ratings --file hongkong.jsonl --horse "Name of a horse"
horse-racing-analysis ratings --file hongkong.jsonl --update
```

A horse goes up after every race by which horses it finished in front of, and how good those were. So one that is third against the best can stand above one that wins against the weakest. A horse 100 points above another should finish in front 64 times in 100. Horses that fall or are pulled up count as behind all that finished.

How far a race moves a rating is not set by hand. The tool tries 45 sets of rules on the earlier races, keeps the one whose chances came truest, and is then judged on the last year, which had no part in it. Beside it stand three simpler ways: the last race, the last five, and all races.

It takes one call a race. A run that is cut off goes on from the last race in the file. **Ratings say most where the same horses keep meeting,** as in Hong Kong, or at a few courses that share one group of horses:

```bash
horse-racing-analysis ratings --region GB --course Wolverhampton --course Southwell --file sand.jsonl
```

### What the ratings show

3,664 flat races in Hong Kong from January 2022 to December 2026, with 3,540 horses, at Sha Tin and Happy Valley. The test is on the 757 races of the last twelve months.

When two horses met that had both run before, did the higher one finish in front? 48,006 pairs:

| Judged by | In front | Fewer than the ratings, of a hundred |
|---|---:|---|
| The ratings | 63.3% | |
| Rivals beaten in its last race | 62.2% | 1.1, probably 0.4 to 1.9 |
| Rivals beaten in its last five | 63.7% | -0.4, probably -0.9 to 0.2 |
| Rivals beaten in all its races | 62.2% | 1.1, probably 0.6 to 1.6 |

- **The ratings do no better than the last five races.** They beat the last race alone and the average of a whole career, by about one pair in a hundred. Judged on two years and not one, it came out the same.
- **The highest rated horse won 16.6% of the races** in which every horse had run before. Drawing a name from a hat wins 8.6%.
- **Recent form counts for much here.** The tool learned a step of 110 points a race, a big one, and four times that in a first race.
- **The chances are too sure of themselves.** Read them as an order, and take the figure with care:

| The chance it gave the higher horse | Pairs | Said, on average | Came true |
|---|---:|---:|---:|
| 50 to 60% | 16,187 | 55% | 54% |
| 60 to 70% | 13,971 | 65% | 61% |
| 70 to 80% | 10,569 | 75% | 69% |
| 80 to 90% | 6,211 | 84% | 79% |
| 90 to 100% | 1,068 | 92% | 87% |

**The highest rated on 23 December 2026:** Ka Ying Rising (+929), My Wish (+687), Raging Blizzard (+648), Fast Network (+635) and Little Paradise (+635). 0 is an average horse.

In handicaps the better horse carries more weight, so that all have a chance. That pulls the test towards 50% on purpose, and no rating made from places can reach a high figure there.

## Sires

```bash
horse-racing-analysis sires --from 2019 --to 2025
horse-racing-analysis sires --by distance
horse-racing-analysis sires --by going --placed
horse-racing-analysis sires "Frankel" --from 2021
```

Tables of sires are full of luck: one good horse, or ten lucky runs, can put a sire on top. This one lists the likely best first, by the three-year-olds on the Flat in Britain unless you choose otherwise. It prints how far sires really differ, and whether it holds: sires in five groups by the years before, and how their next lot of horses then did.

With `--by distance` or `--by going` it also says whether some sires' runners take to it more than others', beyond how good they are, and whose do most. With a name it prints one sire's runners by year, age, distance and going, beside all runners in the same races.

### What the sires show

**The sire tells.** Three-year-olds on the Flat in Britain from 2017 to 2025: 612 sires with 161,209 runs, of which 11.5% were won. Once luck is taken out, sires still differ by about 3.3 points in a hundred, probably 2.2 to 4.5.

**It holds for the next lot of horses.** Sires in five groups by the years before, and how their runners did in the year after:

| Sires by the years before | Runs | Won | Probably | In the first three |
|---|---:|---:|---|---:|
| Best fifth | 28,086 | 15.0% | 13.6% to 16.6% | 40.2% |
| Second fifth | 18,374 | 11.6% | 11.0% to 12.2% | 33.6% |
| Middle fifth | 19,876 | 10.6% | 10.1% to 11.1% | 31.6% |
| Fourth fifth | 21,743 | 9.9% | 9.3% to 10.4% | 30.8% |
| Last fifth | 17,711 | 9.1% | 8.5% to 9.8% | 28.2% |

The five that are likely best, with luck taken out:

| Sire | Horses | Runs | Won | Likely | Probably |
|---|---:|---:|---:|---:|---|
| Dubawi | 518 | 2,085 | 22.7% | 22.1% | 20.7% to 23.6% |
| Farhh | 97 | 487 | 20.9% | 19.1% | 16.2% to 22.0% |
| Kingman | 365 | 1,660 | 19.2% | 18.8% | 17.2% to 20.4% |
| Frankel | 426 | 1,888 | 19.1% | 18.7% | 17.2% to 20.2% |
| Shamardal | 211 | 843 | 18.6% | 17.7% | 15.5% to 19.9% |

- **Soft ground is where sires really part.** Beyond how good they are, their runners differ by another 3.2 points in a hundred on soft or heavy going, probably 1.5 to 4.6. On firm, good, good to soft and sand there is no clear sign of it.
- **By distance, only the middle ones show it:** 2.3 points, probably 1.4 to 2.9. For sprints, miles and staying races it could all be luck.
- **A sire's figures are not only the sire.** The best get the best mares, owners and trainers.

## Families

```bash
horse-racing-analysis families --from 2017 --to 2025
horse-racing-analysis families --age 2
```

When a horse wins a big race, people start watching its younger brother or sister. This compares horses of the same mother at the same age, and works out how much they really share once luck is taken out. A mare has one foal a year, so all her three-year-old runners of 2025 are one horse, and those of 2024 are its elder brother or sister.

### What the families show

**Yes, but only in part.** Of all that sets one horse's winning apart from another's, brothers and sisters share about a third.

```bash
horse-racing-analysis families --from 2017 --to 2025 --file three.jsonl
```

These are three-year-olds with three runs or more in the year, on the Flat in Britain: 22,643 horses with 153,512 runs. 5,553 mares had two or more of them, which makes 14,081 pairs of brothers and sisters.

| Elder brothers and sisters | Horses | Runs | Won | Probably |
|---|---:|---:|---:|---|
| Had not won | 3,179 | 22,182 | 10.9% | 10.4% to 11.3% |
| Won less than 1 race in 10 | 970 | 6,924 | 10.9% | 10.1% to 11.7% |
| Won 1 in 10 to 1 in 5 | 2,234 | 15,621 | 11.3% | 10.8% to 11.8% |
| Won more than 1 in 5 | 2,606 | 16,652 | 13.8% | 13.2% to 14.4% |

| | How far horses really differ | Of that, brothers and sisters share | Probably |
|---|---:|---:|---|
| Winning | 7.6 points in a hundred | 32% | 24% to 39% |
| Coming in the first three | 16.2 points in a hundred | 21% | 17% to 25% |

- **Only a very good family stands out.** Horses whose elder brothers and sisters won more than one race in five did clearly better. Below that, the record of the elder ones hardly mattered.
- **Even then most races are lost.** From the best families, 13.8% of runs were won, so 86 in a hundred were not.
- **Two thirds is something else.** Most of what makes one horse better than another is not shared with a brother or sister.
- **What they share is more than the mother:** often the owner and trainer too, and sometimes the father.

## Days between races

```bash
horse-racing-analysis days --horses 800 --from 2018 --to 2025
horse-racing-analysis days --type Hurdle --horses 800
horse-racing-analysis days --races hongkong.jsonl
```

Tables of all runners by days off cannot say what suits a horse, because the horses that come back in a week are not the horses that rest for months. This sets **every horse beside itself**: how many more or fewer rivals it beats than after 15 to 28 days, the usual gap, and how the second run back after a long break goes.

A run is set beside the horse's **later** runs, never its earlier ones. A horse that ran well is often out again soon, so the days off say something about the runs before them. With `--races` it uses the races that `ratings` keeps in a file, with no calls at all.

### What the days show

Rivals beaten in a hundred, more or fewer than **the same horse** beat after 15 to 28 days:

| Days off | Flat, Britain | Hurdles, Britain | Flat, Hong Kong |
|---|---|---|---|
| 1 to 7 | **+5.4**, probably 3.7 to 7.0 | +6.7, probably 1.2 to 12.2 | +2.1, probably -0.2 to 4.4 |
| 8 to 14 | +0.1 | -0.1 | -0.3 |
| 29 to 42 | -0.1 | 0.0 | **+1.3**, probably 0.4 to 2.2 |
| 43 to 60 | -2.2, probably -3.9 to -0.5 | -0.1 | +1.2 |
| 61 to 90 | -1.0 | -2.4 | -0.2 |
| 91 to 180 | **-4.2**, probably -6.1 to -2.3 | -3.0, probably -6.1 to 0.1 | -0.1 |
| Over 180 | **-5.5**, probably -7.5 to -3.4 | -1.9 | -0.4 |
| The second run back | **-2.5**, probably -3.9 to -1.1 | -1.0 | -1.2 |
| Runs | 27,549 | 8,947 | 42,970 |
| Horses | 1,147 | 698 | 2,748 |

What is clear stands in bold. Britain is from 2018 to 2025, and Hong Kong from 2022 to 2026.

- **On the Flat in Britain a long break costs something,** and the second run back is worse too, not only the first.
- **Those out again within a week did better than usual.** That need not be the short gap: trainers run a horse again so soon when it is well, and this cannot tell the two apart.
- **Over hurdles nothing is sure.** The figures lean the same way, but the runs are too few.
- **In Hong Kong breaks cost nothing that shows.** The figures cannot say why it is different there.

A trainer who sees that a horse is tired leaves it at home, and that run is never run. So these figures are about horses that were thought ready.

## Choices

Every command takes `--json`, for every figure as JSON.

**`ratings`**

| Choice | What it does |
|---|---|
| `--region HK` | Where the races are run, such as `KOR`, `GB` or `IRE`. `HK` when left out |
| `--course NAME` | Only this course. Give it once for each |
| `--type Hurdle` | `Flat`, `Hurdle`, `Chase` or `NH Flat`. `Flat` when left out |
| `--from`, `--to` | The first and last day. Four years back to yesterday when left out |
| `--file races.jsonl` | Keep the races, and use them from then on |
| `--update` | Add the races run since the file was read |
| `--test 2` | Judge the ratings on the last two years. 1 when left out |
| `--horse NAME` | The rating of this horse. When two share a name, both are shown |
| `--race ID` | Rate the horses of one race, past or to come, by the ratings of now |
| `--show 50` | Horses shown. 20 when left out |

**`sires`**

| Choice | What it does |
|---|---|
| `"Frankel"` | One sire, by name |
| `--from 2017`, `--to 2025` | The first and last year. The last five whole years when left out |
| `--by going` | Whose runners do better at one `distance`, or on one `going`, than elsewhere |
| `--placed` | Count the first three, not only the winner |
| `--age 2` | The age of the runners, 2 to 6. 3 when left out, and every age for one sire |
| `--type Hurdle` | `Flat`, `Hurdle`, `Chase` or `NH Flat`. `Flat` when left out |
| `--region IRE` | Where the races are run. `GB` when left out |
| `--sort won` | The most races won first, or the most `runs`. The `likely` best first when left out |
| `--show 50` | How many sires to print. 15 when left out |
| `--file sires.jsonl` | Keep the figures, and use them from then on |

**`families`**

| Choice | What it does |
|---|---|
| `--from 2017`, `--to 2025` | The first and last year. The last five whole years when left out |
| `--age 2` | The age the horses are compared at, 2 to 6. 3 when left out |
| `--type Hurdle` | `Flat`, `Hurdle`, `Chase` or `NH Flat`. `Flat` when left out |
| `--region IRE` | Where the races are run. `GB` when left out |
| `--least 5` | Runs a horse needs in that year. 3 when left out |
| `--file three.jsonl` | Keep the horses, and use them from then on |

**`days`**

| Choice | What it does |
|---|---|
| `--horses 800` | How many horses to read. 300 when left out. It takes some hundreds to say anything |
| `--from 2018`, `--to 2025` | The first and last year. The last five whole years when left out |
| `--type Hurdle` | `Flat`, `Hurdle`, `Chase` or `NH Flat`. `Flat` when left out |
| `--region IRE` | Where the horses are found. `GB` when left out |
| `--file flat.jsonl` | Keep the runs, and use them from then on |
| `--races hongkong.jsonl` | Use the races that `ratings` keeps in a file |

## How luck is taken out

- **Ratings are judged on races they have not seen.** The range comes from drawing whole days again and again.
- **Sires are followed from year to year.** The three-year-olds of 2024 and those of 2025 are different horses. So what two years of a sire have in common, over hundreds of sires, is neither luck nor a single good horse. A sire with few runs stays near the average, whatever they were.
- **What brothers and sisters have in common is not luck either.** The luck of one horse has nothing to do with that of another, so over thousands of pairs it drops out.
- **A horse beside itself** cannot be better or worse than itself, so what is left is the gap. Eight things are looked at, so each has to be that much surer before the tool calls it clear.

[The tests](tests) try all four on made-up racing in which the truth is known. Where horses, sires or families differ, the tool finds by how much. Where nothing is going on it says so, however striking the plain table looks.

**What none of them can say.** A leading sire gets better mares, and his foals go to better trainers. Brothers and sisters often share an owner and a trainer. The tool measures all of that together, not how much is in the blood.

## Use it in your own code

Each study works on a plain list, from a file or your own:

```python
from horse_racing_analysis import days, families, ratings, sires

book = ratings.Book(ratings.Rules(step=40, first=3, company=0.5))
book.add([ratings.Race("1", "2026-04-01", "Northfield", {"Silver Lane": 1, "Old Harbour": 2, "Quick Step": 3})])
book.add([ratings.Race("2", "2026-04-15", "Northfield", {"Old Harbour": 1, "Quick Step": 2, "Silver Lane": None})])
had = book.before(["Silver Lane", "Old Harbour"])
print(round(ratings.front(had["Old Harbour"], had["Silver Lane"]), 2))      # the chance of being in front

# year, distance or going (none here), sire, horses, runs, won, in the first three
runners = [sires.Row(2024, "", "Silver Lane", 40, 210, 31, 82), sires.Row(2025, "", "Silver Lane", 38, 190, 29, 71)]
print(sires.report(runners, [], (), sires.WINNING)["table"][0]["pct"])       # 15.0

horses = [families.Horse(2023, "Fair Isle", runs=8, won=3, placed=5), families.Horse(2024, "Fair Isle", runs=6, won=1, placed=3)]
print(families.report(horses)["pairs"])                                     # 1

# horse, date, days since its last race, the share of rivals beaten, won
form = [days.Run("Silver Lane", f"2026-0{m}-01", 30 if m > 1 else None, 0.5, False) for m in range(1, 7)]
print(days.verdict(days.report(form)))                                      # too few horses to tell, of course
```

For anything else in the API, such as racecards, form or statistics for trainers and courses, use the [clients](https://github.com/APIHorseRacing).

## The API calls it makes

| Command | Endpoint | How many |
|---|---|---|
| `ratings` | [`GET /v1/races/search`](https://apihorseracing.com/documentation/races-search) and [`GET /v1/races/{race_id}/result`](https://apihorseracing.com/documentation/races-result) | One for each race, and some to find them. It says how many before it begins |
| `sires` | [`GET /v1/analysis/angles`](https://apihorseracing.com/documentation/analysis-angles), and [`GET /v1/analysis/breakdown`](https://apihorseracing.com/documentation/analysis-breakdown) for `--by going` | Some ten for a year of British three-year-olds, and eight or a few more for one sire |
| `families` | [`GET /v1/analysis/angles`](https://apihorseracing.com/documentation/analysis-angles) | About 55 for a year of British three-year-olds |
| `days` | [`GET /v1/horses/{horse_id}/form`](https://apihorseracing.com/documentation/horses-form), with a race search and [its runners](https://apihorseracing.com/documentation/races-runners) to find the horses | About 400 for 300 horses, and none with `--races` |

Over the minute's limit, or while the API is still working out a long question, the tool waits as long as the API asks and then sends the call again.

## Questions

**Is this the official rating?** No. Official ratings are set by handicappers, who also look at weights, distances and how a race was run. This one knows finishing places and nothing else.

**Which sires produce the most winners?** `horse-racing-analysis sires --sort won` lists them by races won. That is mostly a list of who has the most runners, so the usual order is by how often his horses are likely to win.

**How is the going grouped?** In five: firm or good to firm, good, good to soft, soft or heavy, and all-weather or dirt. "Good (Good to Soft in places)" counts as good.

**Does it know a full brother from a half brother?** No. It goes by the mother, which is what brother and sister mean in racing.

**Why rivals beaten, and not wins?** A horse wins about one race in ten, so wins say little about each run. How many it finished in front of says something every time.

**Can one file serve two commands?** The races of `ratings` can be used by `days --races`. Otherwise each command has a file of its own, and says so when it is given another's.

**Does it say which horse will win?** No. It says what past results show. Even the highest rated horse loses most of its races.

**Something is wrong or missing.** For the data or your account, use the [support page](https://apihorseracing.com/support). For this tool, open an [issue](https://github.com/APIHorseRacing/horse-racing-analysis/issues).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE).
