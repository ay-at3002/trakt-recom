"""Vibe understanding: turns free text such as "scary, feel good" into weighted Trakt tag sets.

Each comma-separated part of the text is one vibe. A vibe resolves, in order, to: an exact Trakt tag ("dark comedy"
-> dark-comedy), a mood in LEXICON ("scary" -> horror, supernatural-horror, ...), or word by word to tags, moods and
tag parts ("zombies" -> zombie). Words that resolve to nothing are kept as plain keywords and matched against the
title, tagline and overview. A resolved tag also pulls in its family ("horror" -> body-horror, folk-horror, ...).

A title's score for one vibe is the best weight among its tags (or KEYWORD_HIT for a keyword in its text). Its overall
vibe score is the mean over vibes, so titles that fit every vibe rank first. Pure functions, standard library only.
"""
import re

KEYWORD_HIT = 0.5     # a vibe word found only in the overview counts for less than a matching tag
FAMILY = 0.9          # "horror" -> "folk-horror": nearly as good as the tag itself
PART = 0.7            # a word that is one part of a tag: "robot" -> "giant-robot"
MAX_VIBES = 6
TYPO_SWAP_LEN = 5     # an adjacent swap is a typo from 5 letters: "scray" -> "scary"
TYPO_EDIT_LEN = 6     # one letter added, dropped or changed only from 6 (longer word): "scarf" is not "scary"
GENRE_MOOD_CAP = 3    # a genre tag typed as a word ("romance") adds only its mood's 3 strongest tags (precision)
# Only these broad genre words get their mood's tags on top of the tag itself. A specific tag that is also a mood word
# ("heist", "spy", "detective") stays on its own tag: merging its mood once made "heist" mean every crime title.
GENRE_WORDS = frozenset("action adventure anime comedy crime documentary fantasy horror mystery romance thriller war".split())
BROAD_GENRES = frozenset("""action adventure animation comedy crime documentary drama family fantasy horror mystery romance
    science-fiction thriller""".split())  # never merged into a specific vibe: they would make every such title fit
SAME_AS = {"children": "family", "cartoon": "animation"}  # a word that names a broad genre in other words keeps it
RELATED = 0.45        # a specific tag's related tags ("spy" -> undercover) show and rank, but stay below FIT
NO_PART = frozenset("post one man making eve based".split())  # tag parts too generic to match alone
NO_SPREAD = frozenset({"women-s-prison"})  # niche tags a family never pulls in ("prison" does not mean this)
FIT = 0.5             # a title "fits" a vibe at this weight or more (rows, counts, why-text)

FILLER = set("""a an the and or of to in on with for something some show shows series movie movies film films tv
    that this i im want wanna like really very kinda kind sort bit little more most vibe vibes mood feel feeling type
    please me my give get anything stuff your worthy story stories tale tales about based""".split())


def _m(aliases, tags, keywords=()):
    return aliases, tags, tuple(keywords)


# mood -> {tag: weight}. Weights: 1 = the mood itself, ~0.7 = usually fits, ~0.4 = sometimes fits.
_MOODS = [
    _m("scary spooky creepy terrifying frightening horrifying chilling eerie haunting nightmare nightmarish fear afraid"
       " jumpscare jumpscares shiver goosebumps horror sinister menacing macabre dread dreadful ghostly spectral ghoulish"
       " scariest spookiest creepiest freaky", {
        "horror": 1, "supernatural-horror": 1, "psychological-horror": 1, "folk-horror": 1, "cosmic-horror": 1,
        "body-horror": 0.9, "gothic-horror": 1, "survival-horror": 1, "sci-fi-horror": 0.9, "teen-horror": 0.9,
        "holiday-horror": 0.8, "horror-anthology": 1, "haunted-house": 1, "haunting": 1, "possession": 1, "occult": 0.9,
        "paranormal": 0.8, "paranormal-investigation": 0.8, "found-footage": 0.8, "slasher": 0.9, "creature-feature": 0.8,
        "monster": 0.7, "demon": 0.8, "zombie": 0.8, "vampire": 0.6, "werewolf": 0.7, "home-invasion": 0.8,
        "nightmare": 0.9, "halloween": 0.7, "gore": 0.6, "stalker": 0.6, "serial-killer": 0.5, "suspense": 0.4,
        "psychological-thriller": 0.4, "supernatural": 0.5, "gothic": 0.6},
       ["haunted", "terrifying", "terror", "nightmare", "demonic", "possessed", "sinister", "evil", "curse", "cursed"]),
    _m("gory bloody gruesome brutal violent splatter savage vicious grisly", {
        "gore": 1, "slasher": 0.9, "body-horror": 0.9, "cannibal": 0.8, "horror": 0.6, "revenge-thriller": 0.5,
        "one-man-army": 0.5, "martial-arts": 0.3}),
    _m("funny hilarious comedy comedic laugh laughs lol humor humour silly goofy fun entertaining amusing comical"
       " hysterical", {
        "comedy": 1, "sitcom": 1, "romcom": 0.8, "dark-comedy": 0.9, "workplace-comedy": 1, "buddy-comedy": 1,
        "slapstick-comedy": 1, "screwball-comedy": 1, "sketch-comedy": 1, "stand-up-comedy": 1, "stoner-comedy": 0.9,
        "teen-comedy": 0.9, "sex-comedy": 0.7, "action-comedy": 0.9, "horror-comedy": 0.8, "parody": 0.9, "farce": 0.9,
        "satire": 0.8, "mockumentary": 0.9, "dramedy": 0.6, "absurd": 0.7, "adult-humor": 0.7}),
    _m("dark-humor dark-humour black-comedy deadpan cynical", {
        "dark-comedy": 1, "satire": 0.7, "absurd": 0.6, "adult-animation": 0.5, "political-satire": 0.6}),
    _m("feel-good feelgood wholesome heartwarming cozy cosy comfort comforting warm sweet cute lighthearted"
       " light-hearted happy cheerful pleasant gentle soothing relaxing chill calm calming peaceful serene tender"
       " sentimental sunny upbeat bright mellow breezy easygoing laid-back joyful joyous playful delightful adorable"
       " lovely", {
        "slice-of-life": 1, "iyashikei": 0.8, "family": 0.7, "romcom": 0.7, "sitcom": 0.6, "workplace-comedy": 0.6,
        "comedy": 0.4, "coming-of-age": 0.5, "children": 0.4, "friends-to-lovers": 0.6, "cooking-competition": 0.6,
        "travelogue": 0.6, "christmas": 0.6, "holiday": 0.6, "fairy-tale": 0.5, "dramedy": 0.5, "lifestyle": 0.5}),
    _m("sad tearjerker tear-jerker emotional cry crying heartbreaking heartbreak tragic depressing melancholy bittersweet"
       " moving touching sorrowful mournful grief grieving gloomy somber sombre poignant wistful lonely melancholic"
       " weepy tearful", {
        "tragedy": 1, "tragic-love": 1, "melodrama": 0.9, "romantic-drama": 0.8, "family-drama": 0.7, "drama": 0.4,
        "psychological-drama": 0.4, "war": 0.4, "coming-of-age": 0.4}),
    _m("dark gritty bleak grim moody brooding heavy disturbing twisted nihilistic harrowing raw unflinching grimy seedy", {
        "neo-noir": 1, "film-noir": 0.9, "psychological-thriller": 0.8, "psychological-drama": 0.8, "dark-fantasy": 0.9,
        "crime": 0.4, "organized-crime": 0.7, "dystopia": 0.7, "post-apocalyptic-future": 0.6, "serial-killer": 0.7,
        "dark-comedy": 0.5, "anti-hero": 0.7, "tragedy": 0.5, "psychological-horror": 0.6, "revenge-thriller": 0.6,
        "seinen": 0.5}),
    _m("tense intense suspenseful suspense thrilling thriller gripping edge-of-seat edge-of-your-seat edge-of-the-seat"
       " nail-biting adrenaline anxious nervous paranoid riveting heart-pounding pulse-pounding white-knuckle taut"
       " nerve-wracking", {
        "thriller": 1, "suspense": 1, "psychological-thriller": 1, "political-thriller": 0.9, "spy-thriller": 0.9,
        "revenge-thriller": 0.9, "comedy-thriller": 0.6, "erotic-thriller": 0.6, "christmas-thriller": 0.7,
        "survival": 0.7, "home-invasion": 0.7, "heist": 0.6, "crime": 0.4, "stalker": 0.6}),
    _m("mind-bending mindbending trippy cerebral smart clever intelligent thought-provoking philosophical complex"
       " twisty twist twists puzzle confusing psychedelic hallucinatory heady existential", {
        "psychological-thriller": 0.8, "science-fiction": 0.4, "time-travel": 0.9, "surreal": 1, "mystery": 0.4,
        "artificial-intelligence-a-i": 0.7, "cyberpunk": 0.6, "dystopia": 0.6, "neo-noir": 0.5, "cosmic-horror": 0.5,
        "alternate-history": 0.6, "psychological-drama": 0.4, "murder-mystery": 0.5}),
    _m("weird strange quirky odd bizarre offbeat surreal absurd wacky eccentric peculiar kooky outlandish", {
        "surreal": 1, "absurd": 1, "cult": 0.8, "b-movie": 0.7, "dark-comedy": 0.6, "adult-animation": 0.5,
        "stop-motion": 0.5, "farce": 0.5}),
    _m("mystery mysterious whodunit whodunnit detective sleuth investigation clues enigmatic cryptic puzzling"
       " sleuthing", {
        "mystery": 1, "murder-mystery": 1, "detective": 1, "amateur-detective": 1, "crime-investigation": 0.9,
        "police-procedural": 0.8, "true-crime": 0.6, "neo-noir": 0.6, "film-noir": 0.6, "paranormal-investigation": 0.6}),
    _m("epic grand sweeping saga legendary massive grandiose majestic monumental", {
        "epic": 1, "historical-epic": 1, "high-fantasy": 0.9, "space-opera": 0.9, "sword-and-sorcery": 0.7, "war": 0.6,
        "quest": 0.7, "mythology": 0.7, "peplum": 0.6, "wuxia": 0.6, "xianxia": 0.6}),
    _m("action action-packed explosive explosions fights fighting fight badass", {
        "action": 1, "action-hero": 1, "one-man-army": 1, "martial-arts": 0.9, "kung-fu": 0.8, "combat": 0.8,
        "superhero": 0.7, "spy": 0.6, "action-comedy": 0.8, "military": 0.6, "samurai": 0.7, "wuxia": 0.7,
        "vigilante": 0.7, "heist": 0.5, "mecha": 0.6, "tokusatsu": 0.6}),
    _m("adventure adventurous journey exploration explore treasure voyage expedition daring", {
        "adventure": 1, "quest": 1, "treasure-hunt": 1, "swashbuckler": 0.9, "road-trip": 0.8, "space-travel": 0.7,
        "isekai": 0.6, "survival": 0.5, "high-fantasy": 0.6}),
    _m("romantic romance love lovey swoony steamy sexy passionate flirty swoon smitten amorous lovers", {
        "romance": 1, "romcom": 0.9, "romantic-drama": 1, "romantic-fantasy": 0.9, "slow-burn-romance": 1,
        "friends-to-lovers": 1, "rivals-to-lovers": 1, "forbidden-love": 1, "tragic-love": 0.8, "teen-romance": 0.9,
        "gay-romance": 0.9, "dark-romance": 0.8, "marriage-of-convenience": 0.9, "interspecies-romance": 0.8,
        "erotic-thriller": 0.5, "shoujo": 0.6, "josei": 0.6}),
    _m("slow-burn slow slowburn patient atmospheric", {
        "slow-burn-romance": 0.9, "psychological-drama": 0.6, "iyashikei": 0.6, "neo-noir": 0.5, "neo-western": 0.6,
        "historical-drama": 0.5, "gothic": 0.5, "folk-horror": 0.5}),
    _m("space futuristic future sci-fi scifi spaceship aliens alien robots", {
        "science-fiction": 1, "space-opera": 1, "space-travel": 1, "alien-invasion": 0.9, "cyberpunk": 0.8,
        "artificial-intelligence-a-i": 0.8, "cyborg": 0.8, "mecha": 0.7, "dystopia": 0.6, "time-travel": 0.6,
        "sci-fi-horror": 0.7, "steampunk": 0.5}),
    _m("apocalyptic post-apocalyptic apocalypse end-of-the-world doomsday wasteland", {
        "post-apocalyptic-future": 1, "dystopia": 0.8, "zombie": 0.8, "survival": 0.8, "disaster": 0.8,
        "alien-invasion": 0.6, "kaiju": 0.5}),
    _m("magic magical fantasy enchanted wizards witches dragons fairy", {
        "fantasy": 1, "magic": 1, "high-fantasy": 1, "urban-fantasy": 0.9, "dark-fantasy": 0.9, "romantic-fantasy": 0.8,
        "teen-fantasy": 0.8, "sword-and-sorcery": 0.9, "fairy-tale": 0.9, "witch": 0.9, "mythology": 0.7,
        "isekai": 0.7, "xianxia": 0.7, "xuanhuan": 0.7}),
    _m("historical history period costume medieval ancient", {
        "historical-drama": 1, "historical-epic": 1, "history": 1, "jidaigeki": 0.9, "samurai": 0.7, "peplum": 0.8,
        "swashbuckler": 0.6, "alternate-history": 0.6, "war": 0.6, "docudrama": 0.6, "western": 0.5}),
    _m("crime criminal gangster mob mafia heist robbery underworld", {
        "crime": 1, "organized-crime": 1, "gangster": 1, "mafia": 1, "yakuza": 1, "heist": 1, "drug-crime": 0.9,
        "neo-noir": 0.7, "police-procedural": 0.6, "crime-investigation": 0.7, "true-crime": 0.6, "undercover": 0.8}),
    _m("documentary documentaries docuseries docu", {  # documentaries first; dramatised true stories below FIT
        "documentary": 1, "biographical-documentary": 0.9, "science-documentary": 0.9, "crime-documentary": 0.8,
        "music-documentary": 0.8, "historical-documentary": 0.8, "docudrama": 0.4}),
    _m("true-story real based-on-true-story factual real-life", {
        "docudrama": 1, "true-crime": 0.9, "documentary": 0.9, "biographical-documentary": 1, "crime-documentary": 0.9,
        "history": 0.7, "music-documentary": 0.8, "science-documentary": 0.8}),
    _m("political politics conspiracy power", {
        "political-drama": 1, "political-thriller": 1, "political-satire": 0.9, "spy-thriller": 0.6, "journalism": 0.6,
        "legal-drama": 0.5}),
    _m("inspiring inspirational motivational uplifting underdog triumphant", {
        "sports-drama": 0.8, "coming-of-age": 0.8, "docudrama": 0.8, "biographical-documentary": 0.7, "sports": 0.5,
        "family-drama": 0.5, "mountaineering": 0.5, "boxing": 0.5, "slice-of-life": 0.4, "iyashikei": 0.4,
        "superhero": 0.4}),
    _m("hopeful heartening optimistic encouraging life-affirming", {
        "slice-of-life": 0.8, "dramedy": 0.7, "iyashikei": 0.6, "family-drama": 0.5, "romcom": 0.5,
        "coming-of-age": 0.4, "sports-drama": 0.4}),  # coming-of-age alone let in Mean Girls and Furiosa
    _m("meditative contemplative quiet reflective introspective thoughtful pensive", {
        "slice-of-life": 0.8, "iyashikei": 0.7, "neo-western": 0.5, "magic-realism": 0.5, "family-drama": 0.4,
        "psychological-drama": 0.4, "historical-drama": 0.3}),  # psychological-drama alone let in crime dramas
    _m("dreamy dreamlike ethereal hypnotic hazy", {
        "magic-realism": 1, "romantic-fantasy": 0.7, "fairy-tale": 0.6, "surreal": 0.4, "slow-burn-romance": 0.4,
        "psychological-drama": 0.3}),  # surreal alone let in horror and war films
    _m("war wartime warfare battlefield", {
        "war": 1, "military": 0.8, "combat": 0.6, "historical-epic": 0.6, "historical-drama": 0.5}),
    _m("anime", {
        "anime": 1, "shounen": 0.8, "seinen": 0.7, "shoujo": 0.7, "isekai": 0.6, "mecha": 0.6, "josei": 0.6,
        "donghua": 0.5, "hand-drawn-animation": 0.4}),
    _m("nostalgic nostalgia retro classic old-school throwback 80s 90s", {
        "cult": 0.8, "cartoon": 0.6, "hand-drawn-animation": 0.6, "film-noir": 0.6, "silent-cinema": 0.7, "sitcom": 0.5,
        "b-movie": 0.6, "spaghetti-western": 0.6}),
    _m("teen teenage high-school highschool young", {
        "teen-drama": 1, "teen-comedy": 1, "teen-romance": 1, "teen-fantasy": 1, "teen-horror": 1, "young-adult": 1,
        "coming-of-age": 0.9, "school-life": 0.9, "shounen": 0.5}),
    _m("kids kid family-friendly children child", {
        "children": 1, "family": 1, "cartoon": 0.8, "computer-animation": 0.6, "fairy-tale": 0.7, "stop-motion": 0.5}),
    _m("animated cartoon cartoons", {
        "animation": 1, "cartoon": 1, "computer-animation": 1, "hand-drawn-animation": 1, "stop-motion": 1,
        "adult-animation": 1, "anime": 0.9, "donghua": 0.9}),
    _m("binge bingeable binge-worthy bingeworthy addictive addicting", {
        "thriller": 0.4, "mystery": 0.4, "murder-mystery": 0.6, "teen-drama": 0.5, "soap-opera": 0.5, "sitcom": 0.5,
        "psychological-thriller": 0.6, "reality-competition": 0.5}),
    _m("musical music songs singing", {
        "musical": 1, "jukebox-musical": 1, "music": 1, "music-documentary": 0.8, "concert-film": 0.8,
        "show-business": 0.5}),
    _m("christmas xmas festive holiday holidays", {
        "christmas": 1, "christmas-eve": 1, "holiday": 1, "santa-claus": 0.9, "christmas-thriller": 0.7,
        "holiday-horror": 0.6}),
    _m("sporty sports sport athletic game competition", {
        "sports": 1, "sports-drama": 1, "american-football": 0.9, "football-soccer": 0.9, "basketball": 0.9,
        "baseball": 0.9, "boxing": 0.9, "extreme-sports": 0.9, "reality-competition": 0.6, "game-show": 0.6}),
    _m("courtroom legal lawyer lawyers", {"legal-drama": 1, "courtroom-drama": 1, "political-drama": 0.4}),
    _m("medical hospital doctor doctors", {"medical-drama": 1}),
    _m("office workplace work job", {"workplace": 1, "workplace-comedy": 1, "medical-drama": 0.5, "legal-drama": 0.5}),
    _m("spy spies espionage secret-agent", {"spy": 1, "spy-thriller": 1, "undercover": 0.8, "political-thriller": 0.6}),
    _m("supernatural paranormal ghosts ghost spirits otherworldly", {
        "supernatural": 1, "paranormal": 1, "haunting": 0.9, "haunted-house": 0.9, "occult": 0.8,
        "paranormal-investigation": 0.9, "supernatural-horror": 0.8, "urban-fantasy": 0.6, "witch": 0.6, "demon": 0.6}),
    _m("short quick", {"sitcom": 0.6, "sketch-comedy": 0.6, "stand-up-comedy": 0.5, "horror-anthology": 0.4}),
    # subjects: nouns people name a story by ("shark movies", "cowboy stories", "con artists") -> the tags for them
    _m("shark sharks", {"animal-attack": 1, "creature-feature": 0.8, "survival": 0.6, "disaster": 0.4}),
    _m("animals talking-animals pets pet dog dogs puppy puppies cat cats", {
        "family": 0.7, "children": 0.6, "computer-animation": 0.6, "hand-drawn-animation": 0.4}),
    _m("racing race races racer motorsport motorsports car cars", {
        "sports": 0.8, "extreme-sports": 0.8, "sports-drama": 0.7, "road-trip": 0.3}),
    _m("cowboy cowboys frontier ranch outlaw outlaws gunslinger", {
        "western": 1, "neo-western": 0.9, "spaghetti-western": 0.7}),
    _m("small-town smalltown village", {
        "slice-of-life": 0.7, "family-drama": 0.6, "neo-western": 0.4, "murder-mystery": 0.4}),
    _m("con-artist con-artists conman conmen grifter grifters scam scams swindle swindler", {
        "heist": 1, "comedy-thriller": 0.5, "undercover": 0.4, "organized-crime": 0.3}),
    _m("ninja ninjas", {"martial-arts": 1, "kung-fu": 0.7, "samurai": 0.6, "assassin": 0.6}),
    _m("royal royals royalty king kings queen queens kingdom monarchy palace", {
        "historical-drama": 0.9, "historical-epic": 0.7, "political-drama": 0.5, "high-fantasy": 0.4}),
    _m("ocean oceans sea seas island islands shipwreck submarine underwater", {
        "survival": 0.7, "disaster": 0.6, "swashbuckler": 0.4, "treasure-hunt": 0.4}),
    _m("jail jails inmate inmates prison-break jailbreak", {"prison": 1, "heist": 0.4}),
    _m("wedding weddings bride brides marriage", {
        "romcom": 1, "marriage-of-convenience": 0.7, "romantic-drama": 0.5}),
    _m("cop cops police policeman policemen", {
        "police-procedural": 1, "buddy-cop": 0.9, "crime-investigation": 0.8, "undercover": 0.5}),
    _m("casino casinos gambling gambler poker", {"heist": 0.7, "organized-crime": 0.5}),
    # formats: a kind of programme -> its tag
    _m("standup stand-up standup-comedy comedy-special comedy-specials", {"stand-up-comedy": 1, "sketch-comedy": 0.6}),
    _m("sketch sketches sketch-show", {"sketch-comedy": 1, "parody": 0.6}),
    _m("nature wildlife nature-documentary nature-documentaries", {
        "science-documentary": 1, "documentary": 0.7, "travelogue": 0.5}),  # 0.7: below the family spread
    _m("travel travel-show travelling traveling", {"travelogue": 1, "lifestyle": 0.6, "road-trip": 0.4}),
    _m("concert concerts live-music gig", {"concert-film": 1, "music-documentary": 0.8, "music": 0.5}),
    _m("adult-cartoon adult-cartoons cartoons-for-adults adult-animated", {
        "adult-animation": 1, "adult-humor": 0.6, "dark-comedy": 0.5}),
    _m("dating-show dating-shows dating", {"reality": 1, "reality-competition": 0.8, "romcom": 0.4}),
    # situations: when or with whom someone watches -> what usually fits (judgement calls, reviewed by QA)
    _m("date-night datenight", {"romcom": 1, "romantic-drama": 0.7, "thriller": 0.4}),
    _m("rainy-day rainy rainy-days", {"slice-of-life": 0.8, "iyashikei": 0.6, "murder-mystery": 0.5, "mystery": 0.4}),
    _m("late-night latenight midnight", {  # dark and edgy, and also late-night TV
        "psychological-thriller": 0.6, "horror": 0.6, "talk-show": 0.5, "cult": 0.5, "adult-animation": 0.4,
        "stand-up-comedy": 0.4}),
    _m("sunday lazy-sunday sunday-afternoon weekend lazy", {
        "slice-of-life": 0.7, "sitcom": 0.6, "romcom": 0.5, "family": 0.5}),
    _m("sleepover sleepovers slumber-party", {"teen-comedy": 0.9, "teen-horror": 0.8, "romcom": 0.5}),
    _m("family-night family-movie-night movie-night", {
        "children": 1, "computer-animation": 0.8, "family": 0.7, "adventure": 0.4}),  # family < 0.8: no family-drama
    _m("girls-night girls-night-in", {"romcom": 1, "romantic-drama": 0.6, "teen-comedy": 0.4}),
    _m("comfort-watch comfort-show rewatch rewatchable", {
        "sitcom": 1, "slice-of-life": 0.8, "romcom": 0.6, "iyashikei": 0.5}),
    _m("background background-tv fall-asleep falling-asleep bedtime", {
        "sitcom": 0.8, "slice-of-life": 0.7, "iyashikei": 0.6, "travelogue": 0.5}),
    _m("halloween-night spooky-season", {"halloween": 1, "horror": 0.6, "horror-comedy": 0.6, "teen-horror": 0.5}),
    _m("summer summertime summery", {"coming-of-age": 0.7, "teen-comedy": 0.6, "road-trip": 0.6, "romcom": 0.5}),
    _m("short-episodes bite-sized quick-watch", {"sitcom": 0.8, "sketch-comedy": 0.6, "stand-up-comedy": 0.5}),
    _m("romantic-comedy romantic-comedies rom-com rom-coms romcoms", {
        "romcom": 1, "romance": 0.7, "friends-to-lovers": 0.7, "rivals-to-lovers": 0.7, "workplace-romance": 0.7,
        "screwball-comedy": 0.6, "comedy": 0.4}),
    _m("pirate pirates swashbuckling buccaneer seafaring sailing", {
        "swashbuckler": 1, "adventure": 0.4, "treasure-hunt": 0.9, "quest": 0.5, "high-fantasy": 0.3}),
    _m("cooking baking bake baker chef chefs food foodie culinary cook kitchen", {
        "cooking-competition": 1, "lifestyle": 0.7, "reality-competition": 0.6, "travelogue": 0.3}),
    _m("whimsical fanciful storybook charming enchanting", {
        "fairy-tale": 1, "magic": 0.8, "family": 0.6, "children": 0.5, "stop-motion": 0.5, "surreal": 0.5,
        "high-fantasy": 0.4}),
    _m("unsettling uneasy unnerving disquieting ominous", {
        "psychological-horror": 1, "psychological-thriller": 0.8, "folk-horror": 0.7, "surreal": 0.6,
        "gothic-horror": 0.6, "cosmic-horror": 0.5, "supernatural-horror": 0.5}),
    _m("witty banter banterish snappy sarcastic sarcasm quippy", {
        "screwball-comedy": 1, "buddy-comedy": 0.9, "romcom": 0.8, "sitcom": 0.8, "comedy": 0.4,
        "workplace-comedy": 0.6, "dramedy": 0.5}),
    _m("cutthroat ruthless backstabbing ambition ambitious scheming", {
        "political-drama": 0.8, "workplace": 0.6, "legal-drama": 0.5, "reality-competition": 0.5, "organized-crime": 0.4,
        "anti-hero": 0.5}),
    _m("revenge vengeance vengeful vendetta payback avenger", {
        "revenge-thriller": 1, "vigilante": 0.8, "one-man-army": 0.7, "assassin": 0.6, "anti-hero": 0.5,
        "action-hero": 0.5}),
    _m("friendship friendships buddies besties found-family chosen-family", {
        "buddy-comedy": 0.8, "bromance": 0.9, "buddy-cop": 0.7, "friends-to-lovers": 0.6, "family": 0.6,
        "coming-of-age": 0.5, "adventure": 0.4}),
    _m("campy cheesy trashy guilty-pleasure schlocky", {
        "b-movie": 1, "cult": 0.8, "parody": 0.7, "soap-opera": 0.6, "creature-feature": 0.5}),
]

LEXICON = {}
for aliases, tags, kws in _MOODS:
    entry = {"tags": tags, "keywords": kws}
    for a in aliases.split():
        LEXICON.setdefault(a, entry)


def _norm(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\- ]+", " ", text.lower())).strip()


def _singulars(w):
    """Candidate singulars of `w`. "-ies" is ambiguous: "cities" -> "city" but "zombies" -> "zombie", and no rule tells
    them apart, so both are returned and a caller matches against either (the likelier reading first)."""
    if len(w) > 4 and w.endswith("ies"):
        return (w[:-3] + "y", w[:-1])
    if len(w) > 4 and w.endswith(("ches", "shes", "xes", "sses")):
        return (w[:-2],)
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return (w[:-1],)
    return (w,)


def _singular(w):
    return _singulars(w)[0]


def _knows(w, known):
    """True when the word is a lexicon word, a tag in `known`, a plural of one, or one part of a tag ("robot")."""
    forms = _singulars(w)
    return any(f in known or f in LEXICON for f in (w, *forms)) or (
        len(forms[0]) > 2 and any(f in t.split("-") for f in forms if f not in NO_PART for t in known))


def _typo_kind(a, b):
    """"swap" when b is a with two adjacent letters swapped, "edit" when one letter is added, dropped or changed,
    else None: Damerau-Levenshtein distance 1, spelled out."""
    if a == b or abs(len(a) - len(b)) > 1:
        return None
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return "edit"
        if len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]:
            return "swap"
        return None
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    i = next((k for k in range(len(short)) if short[k] != long_[k]), len(short))
    return "edit" if short[i:] == long_[i + 1:] else None


def _correct(w, known, keep=frozenset()):
    """A misspelt word -> the known word one typo away ("scray" -> "scary", "horor" -> "horror"), else the word itself.
    One typo = Damerau-Levenshtein distance 1, same first letter, and long enough that a real word is unlikely to be
    one typo from another: TYPO_SWAP_LEN letters for a swap, TYPO_EDIT_LEN (the longer word) for anything else. Words
    already understood are never changed. The pool is the lexicon's one-word aliases (tried first) and the words inside
    tags. A word in `keep` (the words of the catalogue's titles, taglines and overviews) is a real word, never a typo:
    "stone" stays "stone", not "stoner". Pure stdlib, no model."""
    if len(w) < TYPO_SWAP_LEN or w in FILLER or not w.isalpha() or w in keep or _knows(w, known):
        return w
    aliases = sorted(a for a in LEXICON if "-" not in a and a[:1] == w[0])
    parts = sorted({p for t in known for p in t.split("-") if p[:1] == w[0]} - set(aliases))
    for cand in aliases + parts:
        kind = _typo_kind(w, cand)
        if kind == "swap" and len(w) >= TYPO_SWAP_LEN or kind == "edit" and max(len(w), len(cand)) >= TYPO_EDIT_LEN:
            return cand
    return w


def _protect_tags(text, known):
    """Join spans of the text that spell a known tag with "and" in it ("sword and sorcery" -> "sword-and-sorcery"), so
    the split on " and " below cannot cut it in half."""
    for tag in known:
        if "-and-" in tag:
            text = re.sub(r"(?<![a-z0-9])" + r"[\s-]+".join(map(re.escape, tag.split("-"))) + r"(?![a-z0-9])", tag, text)
    return text


_SEPARATORS = r"[,;/+|]|(?<![a-z0-9-])(?:and|but)(?![a-z0-9-])"  # "eerie but warm" is two vibes
MAX_PHRASE = 4  # words in the longest tag or lexicon phrase tried when segmenting


def _segment(part, known, keep=frozenset()):
    """Text with no explicit separator ("scary feel good") -> units, longest match first: an exact multi-word tag or
    lexicon phrase, else a single word. Filler is dropped; words that resolve to nothing are grouped into ONE keyword
    vibe at the end, not one vibe per word."""
    words_, units, loose, i = [_correct(w, known, keep) for w in part.split()], [], [], 0
    while i < len(words_):
        for n in range(min(MAX_PHRASE, len(words_) - i), 1, -1):
            if "-".join(words_[i:i + n]) in known or "-".join(words_[i:i + n]) in LEXICON:
                units.append(" ".join(words_[i:i + n]))
                i += n
                break
        else:
            w = words_[i]
            i += 1
            if w in FILLER:  # first: "movies", "shows", "film" would otherwise match tag parts (b-movie, film-noir)
                continue
            if _knows(w, known):
                units.append(w)
            else:
                loose.append(w)
    return units + ([" ".join(loose)] if loose else [])


def split_vibes(text, chips=(), known=None, keep=frozenset()):
    """The vibes in the text box (comma, semicolon, slash, plus, ' and ' or ' but ' separated) followed by the chips.
    With none of those separators the text is segmented greedily instead (see `_segment`).
    `known` is the set of tags to protect from the " and " split and to segment by; default: the lexicon's tags.
    `keep`: words never typo-corrected (see `_correct`)."""
    known = KNOWN_TAGS if known is None else known
    text = _protect_tags((text or "").lower(), known)
    if re.search(_SEPARATORS, text):
        parts = [p for p in (_norm(p) for p in re.split(_SEPARATORS, text)) if p]
    else:
        parts = _segment(_norm(text), known, keep)
    out, seen = [], set()
    for p in parts + [_norm(c) for c in chips if c]:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out[:MAX_VIBES]


def _mood_of(word, vocab):
    """The tags a lexicon word adds: its whole mood for a mood word, the 3 strongest for a broad genre word that is
    also a tag ("romance"), and for a specific tag that is also a mood word ("heist") only related tags below FIT, so a
    title fits it through the tag itself. Broad genres are never added (except the word itself)."""
    if word not in LEXICON:
        return {}, ()
    entry = LEXICON[word]
    if word not in vocab:
        return entry["tags"], entry["keywords"]
    mood = {t: w for t, w in entry["tags"].items() if t in (word, SAME_AS.get(word)) or t not in BROAD_GENRES}
    if word in GENRE_WORDS or word in SAME_AS:
        return _strongest(mood, GENRE_MOOD_CAP), entry["keywords"]
    return {t: w * RELATED for t, w in mood.items() if t != word}, ()  # scaled, so the mood's order is kept


def _strongest(tags, n):
    """The n heaviest tags of a mood, ties in lexicon order."""
    return dict(sorted(tags.items(), key=lambda kv: -kv[1])[:n])


def _merge(into, tags, scale=1.0):
    for t, w in tags.items():
        into[t] = max(into.get(t, 0.0), w * scale)


def resolve(vibe, vocab, keep=frozenset(), freq=None):
    """One vibe -> {"text", "tags": {tag: weight}, "keywords": [...]}. `vocab` is the set of tags in the catalogue,
    `keep` the words never typo-corrected, `freq` {tag: titles carrying it}. The tags come back ordered by catalogue
    frequency (most titles first), then general before specific, then lexicon order: `summary` shows equal-weight tags
    in this order, so "scary" leads with `horror`, which many titles carry, not `haunting`, which few do."""
    tags, keywords, exact = {}, set(), set()  # exact: tags typed as such ("documentary"), always shown first
    ordered = sorted(vocab)  # tag order (and so the summary's tie-break) must not depend on the hash seed
    hyph = vibe.replace(" ", "-")
    if hyph in vocab or hyph in LEXICON:
        if hyph in vocab:
            tags[hyph] = 1.0
            exact.add(hyph)
        mood, kws = _mood_of(hyph, vocab)  # see _mood_of: same rule on every path
        _merge(tags, mood)
        keywords |= set(kws)
    else:
        words = [_correct(w, vocab, keep) for w in vibe.replace("-", " ").split() if w not in FILLER]
        # adjacent word pairs first, so "feel good", "true story" and "slow burn" resolve as phrases
        i = 0
        while i < len(words):
            pair = f"{words[i]}-{words[i + 1]}" if i + 1 < len(words) else None
            if pair and (pair in vocab or pair in LEXICON):
                _merge(tags, {pair: 1.0} if pair in vocab else LEXICON[pair]["tags"])
                keywords |= set(LEXICON.get(pair, {}).get("keywords", ()))
                i += 2
                continue
            w = words[i]
            forms = _singulars(w)
            s = forms[0]
            hit = False
            for cand in dict.fromkeys((w, *forms)):  # "zombies" -> zombie, "cities" -> city
                if cand in vocab:
                    tags[cand] = max(tags.get(cand, 0.0), 1.0); hit = True; exact.add(cand)
                if cand in LEXICON:
                    mood, kws = _mood_of(cand, vocab)
                    _merge(tags, mood)
                    keywords |= set(kws); hit = True
            if not hit:
                parts = {t: PART for t in ordered if len(s) > 2 and any(f in t.split("-") for f in forms if f not in NO_PART)}
                if parts:
                    _merge(tags, parts); hit = True
            if not hit and len(s) > 2:
                keywords.update(forms)
            i += 1
    for t, w in list(tags.items()):  # family: "horror" -> "folk-horror", "comedy" -> "buddy-comedy"
        if w < 0.8:  # only strong tags spread, so "sad" (drama 0.5) does not pull in every *-drama
            continue
        for v in ordered:
            if v != t and t in v.split("-") and "-" not in t and v not in NO_SPREAD:
                tags[v] = max(tags.get(v, 0.0), w * FAMILY)
    freq = freq or {}
    pos = {t: i for i, t in enumerate(tags)}
    tags = dict(sorted(tags.items(), key=lambda kv: (kv[0] not in exact, -freq.get(kv[0], 0), kv[0].count("-"), pos[kv[0]])))
    return {"text": vibe, "tags": tags, "keywords": sorted(keywords)}


KNOWN_TAGS = frozenset(t for _, tags, _ in _MOODS for t in tags)


def resolve_all(text, chips, vocab, text_words=frozenset()):
    """`vocab`: tags seen in the catalogue, as a set or as {tag: number of titles carrying it} (the counts order
    equal-weight tags). `text_words`: words of the catalogue's titles, taglines and overviews (`words`), never
    typo-corrected. Lexicon tags are added so a known tag ("zombie") resolves even when no candidate carries it right
    now; the summary then reports zero matches instead of guessing."""
    freq = dict(vocab) if isinstance(vocab, dict) else {}
    vocab = set(vocab) | KNOWN_TAGS
    keep = frozenset(text_words)
    return [resolve(v, vocab, keep, freq) for v in split_vibes(text, chips, vocab, keep)]


def words(text):
    return {f for w in re.findall(r"[a-z]+", text.lower()) for f in _singulars(w)}


def score(item_tags, item_text_words, resolved):
    """Mean over vibes of the best match per vibe, in [0, 1]; None when there are no vibes."""
    if not resolved:
        return None
    total = 0.0
    for r in resolved:
        best = max((r["tags"].get(t, 0.0) for t in item_tags), default=0.0)
        if best < KEYWORD_HIT and any(k in item_text_words for k in r["keywords"]):
            best = KEYWORD_HIT
        total += best
    return total / len(resolved)


def summary(resolved, matches):
    """What the UI shows: each vibe, the tags it was read as (strongest first) and how many titles fit it."""
    out = []
    for r, n in zip(resolved, matches):
        order = {t: i for i, t in enumerate(r["tags"])}  # ties keep resolve's order: frequent, then general, then lexicon
        top = sorted(r["tags"].items(), key=lambda kv: (-kv[1], order[kv[0]]))[:6]
        out.append({"text": r["text"], "tags": [t for t, _ in top], "keywords": r["keywords"][:4], "matches": n})
    return out
