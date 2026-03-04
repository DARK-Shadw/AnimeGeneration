"""Tag all Genshin Impact characters by gender, age, and voice archetype."""
import sys
sys.stdout.reconfigure(encoding='utf-8')

# All playable Genshin characters tagged by gender + voice archetype
GENSHIN_CHARACTERS = {
    # ===== MALE (33) =====
    "Zhongli":            {"gender": "male",   "age": "adult",       "traits": ["deep", "authoritative", "calm", "wise"],         "archetype": "Elder Mentor"},
    "Neuvillette":        {"gender": "male",   "age": "adult",       "traits": ["formal", "dignified", "deep", "reserved"],       "archetype": "Noble Authority"},
    "Alhaitham":          {"gender": "male",   "age": "young_adult", "traits": ["cold", "calculating", "intellectual"],            "archetype": "Cold Intellectual"},
    "Diluc":              {"gender": "male",   "age": "young_adult", "traits": ["serious", "cold", "intense", "brooding"],        "archetype": "Dark Noble"},
    "Kaeya":              {"gender": "male",   "age": "young_adult", "traits": ["smooth", "cunning", "playful", "confident"],     "archetype": "Charming Schemer"},
    "Wriothesley":        {"gender": "male",   "age": "young_adult", "traits": ["gruff", "tough", "commanding", "warm"],          "archetype": "Tough Leader"},
    "Xiao":               {"gender": "male",   "age": "teen",        "traits": ["intense", "brooding", "cold", "reserved"],       "archetype": "Brooding Warrior"},
    "Cyno":               {"gender": "male",   "age": "young_adult", "traits": ["serious", "deadpan", "determined"],              "archetype": "Stoic Fighter"},
    "Kaedehara Kazuha":   {"gender": "male",   "age": "young_adult", "traits": ["calm", "poetic", "gentle", "serene"],            "archetype": "Wandering Poet"},
    "Arataki Itto":       {"gender": "male",   "age": "young_adult", "traits": ["loud", "brash", "energetic", "boisterous"],      "archetype": "Hot-Blooded Brawler"},
    "Venti":              {"gender": "male",   "age": "teen",        "traits": ["light", "cheerful", "playful", "carefree"],      "archetype": "Cheerful Trickster"},
    "Thoma":              {"gender": "male",   "age": "young_adult", "traits": ["warm", "loyal", "friendly", "caring"],           "archetype": "Loyal Retainer"},
    "Bennett":            {"gender": "male",   "age": "teen",        "traits": ["energetic", "optimistic", "earnest"],            "archetype": "Plucky Hero"},
    "Dainsleif":          {"gender": "male",   "age": "adult",       "traits": ["cold", "mysterious", "deep", "melancholic"],     "archetype": "Mysterious Narrator"},
    "Childe":             {"gender": "male",   "age": "young_adult", "traits": ["confident", "menacing", "charming", "aggressive"], "archetype": "Villain Charmer"},
    "Lyney":              {"gender": "male",   "age": "teen",        "traits": ["theatrical", "charming", "dramatic", "witty"],   "archetype": "Showman"},
    "Tighnari":           {"gender": "male",   "age": "young_adult", "traits": ["sharp", "sarcastic", "knowledgeable"],           "archetype": "Sharp Scholar"},
    "Kaveh":              {"gender": "male",   "age": "young_adult", "traits": ["emotional", "dramatic", "passionate"],           "archetype": "Passionate Artist"},
    "Gorou":              {"gender": "male",   "age": "teen",        "traits": ["earnest", "loyal", "energetic", "brave"],        "archetype": "Loyal Soldier"},
    "Shikanoin Heizou":   {"gender": "male",   "age": "teen",        "traits": ["sharp", "witty", "confident", "curious"],        "archetype": "Clever Detective"},
    "Chongyun":           {"gender": "male",   "age": "teen",        "traits": ["calm", "serious", "reserved", "earnest"],        "archetype": "Quiet Exorcist"},
    "Kamisato Ayato":     {"gender": "male",   "age": "young_adult", "traits": ["elegant", "calm", "commanding", "refined"],      "archetype": "Refined Noble"},
    "Baizhu":             {"gender": "male",   "age": "adult",       "traits": ["calm", "gentle", "wise", "mysterious"],          "archetype": "Gentle Healer"},
    "Kinich":             {"gender": "male",   "age": "young_adult", "traits": ["reserved", "determined", "serious"],             "archetype": "Silent Warrior"},
    "Albedo":             {"gender": "male",   "age": "young_adult", "traits": ["calm", "intellectual", "soft", "curious"],       "archetype": "Quiet Genius"},
    "Xingqiu":            {"gender": "male",   "age": "teen",        "traits": ["elegant", "witty", "literary", "playful"],       "archetype": "Literary Youth"},
    "Ororon":             {"gender": "male",   "age": "young_adult", "traits": ["calm", "reserved", "melancholic"],               "archetype": "Melancholic Loner"},
    "Sethos":             {"gender": "male",   "age": "young_adult", "traits": ["earnest", "determined", "warm"],                 "archetype": "Devoted Scholar"},
    "Freminet":           {"gender": "male",   "age": "teen",        "traits": ["shy", "quiet", "gentle", "nervous"],             "archetype": "Shy Youth"},
    "Wanderer":           {"gender": "male",   "age": "teen",        "traits": ["cold", "sharp", "sarcastic", "bitter"],          "archetype": "Bitter Rogue"},
    "Gaming":             {"gender": "male",   "age": "teen",        "traits": ["energetic", "cheerful", "brave"],                "archetype": "Spirited Fighter"},
    "Mika":               {"gender": "male",   "age": "teen",        "traits": ["shy", "gentle", "earnest", "nervous"],           "archetype": "Timid Scout"},
    "Razor":              {"gender": "male",   "age": "teen",        "traits": ["wild", "simple", "fierce", "loyal"],             "archetype": "Wild Child"},

    # ===== FEMALE (44) =====
    "Paimon":             {"gender": "female", "age": "child",       "traits": ["high-pitched", "energetic", "cute", "loud"],     "archetype": "Squeaky Mascot"},
    "Nahida":             {"gender": "female", "age": "child",       "traits": ["wise", "gentle", "calm", "ethereal"],            "archetype": "Divine Child"},
    "Navia":              {"gender": "female", "age": "young_adult", "traits": ["confident", "warm", "commanding", "caring"],     "archetype": "Noble Leader"},
    "Citlali":            {"gender": "female", "age": "young_adult", "traits": ["cold", "reserved", "mysterious"],                "archetype": "Cold Mystic"},
    "Mavuika":            {"gender": "female", "age": "adult",       "traits": ["commanding", "warm", "heroic", "strong"],        "archetype": "Warrior Queen"},
    "Yae Miko":           {"gender": "female", "age": "adult",       "traits": ["sly", "witty", "teasing", "elegant"],            "archetype": "Fox Trickster"},
    "Dehya":              {"gender": "female", "age": "young_adult", "traits": ["fierce", "warm", "brave", "bold"],               "archetype": "Fierce Protector"},
    "Mualani":            {"gender": "female", "age": "teen",        "traits": ["cheerful", "energetic", "carefree", "warm"],     "archetype": "Carefree Surfer"},
    "Furina":             {"gender": "female", "age": "young_adult", "traits": ["dramatic", "theatrical", "emotional"],           "archetype": "Drama Queen"},
    "Ningguang":          {"gender": "female", "age": "adult",       "traits": ["commanding", "elegant", "cold", "calculating"],  "archetype": "Ruthless Empress"},
    "Yoimiya":            {"gender": "female", "age": "teen",        "traits": ["cheerful", "energetic", "warm", "bubbly"],       "archetype": "Bubbly Firework"},
    "Noelle":             {"gender": "female", "age": "teen",        "traits": ["earnest", "gentle", "devoted", "warm"],          "archetype": "Devoted Maid"},
    "Xilonen":            {"gender": "female", "age": "young_adult", "traits": ["cool", "confident", "energetic"],                "archetype": "Cool Artisan"},
    "Layla":              {"gender": "female", "age": "teen",        "traits": ["shy", "sleepy", "gentle", "nervous"],            "archetype": "Sleepy Student"},
    "Beidou":             {"gender": "female", "age": "adult",       "traits": ["bold", "commanding", "brash", "warm"],           "archetype": "Pirate Captain"},
    "Lynette":            {"gender": "female", "age": "teen",        "traits": ["quiet", "reserved", "calm", "monotone"],         "archetype": "Silent Assistant"},
    "Yelan":              {"gender": "female", "age": "young_adult", "traits": ["cool", "mysterious", "sharp", "confident"],      "archetype": "Spy Femme Fatale"},
    "Chasca":             {"gender": "female", "age": "young_adult", "traits": ["calm", "determined", "reserved"],                "archetype": "Quiet Gunslinger"},
    "Kamisato Ayaka":     {"gender": "female", "age": "young_adult", "traits": ["elegant", "gentle", "refined", "warm"],          "archetype": "Graceful Princess"},
    "Nilou":              {"gender": "female", "age": "teen",        "traits": ["gentle", "kind", "innocent", "graceful"],        "archetype": "Gentle Dancer"},
    "Kachina":            {"gender": "female", "age": "child",       "traits": ["cheerful", "brave", "energetic", "cute"],        "archetype": "Plucky Kid"},
    "Clorinde":           {"gender": "female", "age": "young_adult", "traits": ["cold", "serious", "noble", "determined"],        "archetype": "Cold Duelist"},
    "Sayu":               {"gender": "female", "age": "child",       "traits": ["sleepy", "lazy", "cute", "blunt"],               "archetype": "Sleepy Ninja"},
    "Faruzan":            {"gender": "female", "age": "adult",       "traits": ["prideful", "scholarly", "sharp"],                "archetype": "Proud Scholar"},
    "Barbara":            {"gender": "female", "age": "teen",        "traits": ["cheerful", "gentle", "caring", "innocent"],      "archetype": "Idol Healer"},
    "Diona":              {"gender": "female", "age": "child",       "traits": ["feisty", "cute", "determined", "grumpy"],        "archetype": "Feisty Cat Girl"},
    "Hu Tao":             {"gender": "female", "age": "teen",        "traits": ["playful", "mischievous", "cheerful", "quirky"],  "archetype": "Quirky Prankster"},
    "Sigewinne":          {"gender": "female", "age": "child",       "traits": ["gentle", "caring", "sweet", "calm"],             "archetype": "Sweet Nurse"},
    "Raiden Shogun":      {"gender": "female", "age": "adult",       "traits": ["commanding", "cold", "authoritative", "regal"],  "archetype": "Divine Empress"},
    "Sangonomiya Kokomi": {"gender": "female", "age": "young_adult", "traits": ["calm", "gentle", "strategic", "soft"],           "archetype": "Quiet Strategist"},
    "Collei":             {"gender": "female", "age": "teen",        "traits": ["shy", "earnest", "nervous", "warm"],             "archetype": "Shy Ranger"},
    "Chiori":             {"gender": "female", "age": "young_adult", "traits": ["sharp", "confident", "blunt", "stylish"],        "archetype": "Sharp Designer"},
    "Jean":               {"gender": "female", "age": "young_adult", "traits": ["noble", "determined", "serious", "warm"],        "archetype": "Knight Commander"},
    "Candace":            {"gender": "female", "age": "young_adult", "traits": ["noble", "calm", "protective", "warm"],           "archetype": "Desert Guardian"},
    "Xiangling":          {"gender": "female", "age": "teen",        "traits": ["cheerful", "energetic", "passionate"],           "archetype": "Passionate Chef"},
    "Ganyu":              {"gender": "female", "age": "young_adult", "traits": ["gentle", "soft", "diligent", "shy"],             "archetype": "Diligent Secretary"},
    "Emilie":             {"gender": "female", "age": "young_adult", "traits": ["calm", "elegant", "mysterious", "gentle"],       "archetype": "Elegant Perfumer"},
    "Eula":               {"gender": "female", "age": "young_adult", "traits": ["proud", "tsundere", "noble", "sharp"],           "archetype": "Tsundere Noble"},
    "Keqing":             {"gender": "female", "age": "young_adult", "traits": ["sharp", "determined", "serious", "driven"],      "archetype": "Driven Leader"},
    "Klee":               {"gender": "female", "age": "child",       "traits": ["cheerful", "innocent", "energetic", "cute"],     "archetype": "Cute Troublemaker"},
    "Shenhe":             {"gender": "female", "age": "young_adult", "traits": ["cold", "ethereal", "reserved", "calm"],          "archetype": "Ice Maiden"},
    "Ei":                 {"gender": "female", "age": "adult",       "traits": ["gentle", "warm", "curious", "divine"],           "archetype": "Retired Goddess"},
    "Rosaria":            {"gender": "female", "age": "young_adult", "traits": ["cold", "blunt", "dark", "sardonic"],             "archetype": "Dark Nun"},
    "Fischl":             {"gender": "female", "age": "teen",        "traits": ["dramatic", "theatrical", "quirky", "chuuni"],    "archetype": "Chuuni Princess"},
    "Arlecchino":         {"gender": "female", "age": "adult",       "traits": ["cold", "menacing", "calm", "calculating"],       "archetype": "Cold Villainess"},
}

males = {k: v for k, v in GENSHIN_CHARACTERS.items() if v["gender"] == "male"}
females = {k: v for k, v in GENSHIN_CHARACTERS.items() if v["gender"] == "female"}

print(f"TAGGED: {len(males)} male + {len(females)} female = {len(GENSHIN_CHARACTERS)} total")
print()
print("=== MALE VOICE ARCHETYPES (33) ===")
for name, info in males.items():
    print(f"  {name:<25} {info['age']:<12} {info['archetype']:<25} {info['traits']}")
print()
print("=== FEMALE VOICE ARCHETYPES (45) ===")
for name, info in females.items():
    print(f"  {name:<25} {info['age']:<12} {info['archetype']:<25} {info['traits']}")
