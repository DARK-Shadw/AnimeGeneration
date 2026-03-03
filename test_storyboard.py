"""Test the new e-konte storyboard prompt against a real chapter."""
import asyncio
import json
import sys
sys.path.insert(0, ".")

from app.services.llm import call_gemini_json
from app.templates.storyboard_prompt import (
    STORYBOARD_SYSTEM,
    STORYBOARD_PROMPT,
    format_characters_block,
)

CHAPTER_TEXT = """Chapter 1: Young Lord, Gu Changge

"Is this the true face of the Taixuan Holy Land, one of the six Sacred Lands of the Eastern Desolate? You bully the weak to curry favor with the strong, and don't even feel ashamed for pushing your daughter into a pit of fire?!

"From the beginning to the end, not once did you consider asking the Taixuan Holy Maiden for her opinion? Today, I will ask for justice on her behalf!

"If staying quiet in the face of power is what it means to be a disciple of the Taixuan Holy Land, then I don't want this discipleship!

"But please keep this in mind, Taixuan Holy Lord, that I, Ye Chen, will surely return today's shame in the near future!"

Many people stood inside a glorious hall and listened to the angry roars of a young disciple.

A sturdy-looking youth with a handsome face, an unyielding aura, and clenched fists stood in the center of the hall and indignantly roared towards a platform in front of him.

He was Ye Chen, an Inner Sect Disciple of the Taixuan Holy Land.

"WHAT AUDACITY?! How dare a mere Inner Sect Disciple dare confront the Holy Lord? You must be tired of living!"

Next to the youth stood an Inner Sect Elder with a terrifying aura. The Elder's complexion had long turned ugly as he fumed with rage and wanted to shut this disciple's trap with a single slap.

How could they allow a measly Inner Sect Disciple to run wild in the Holy Lord's Hall of their Taixuan Holy Land? After all, they were one of the six major forces of the Eastern Desolate.

Worse still! Today was the day of the Taixuan Holy Son's coronation, and they had invited many small and large forces to witness the event. Everyone stood and watched the farce inside the hall.

Had it not been for him trying to save face for the Holy Land, the Elder would have already slapped this ignorant chump of a disciple to death with a single slap!

A group of Inner Sect Disciples and guests from afar pointed towards Ye Chen and whispered about the show he put up in front of them.

The look in their eyes, as they watched his determined expression, was similar to what one would have when they watched a monkey show.

"Did this Ye Chen lose his mind? Where did he get the guts to spew all that nonsense in the Holy Lord's face?"

"What a fool! His strength is among the better Inner Sect Disciples, and I had heard that an Elder wished to take him in as their True Disciple, but it seems that's gonna be out of the question now."

Some of the onlookers couldn't help but sneer.

"I think he really wants to die today. Once that Young Lord is angered by him, I worry that our entire Taixuan Holy Land might get implicated."

The True Disciple who said this was enraged and worried.

If this Ye Chen somehow angered that mysterious Young Lord, he estimated that the Holy Land wouldn't suffer his wrath alone…the entire Eastern Desolate might get swept up in the storm.

It was because of these thoughts that the Disciple's desire to personally stomp Ye Chen had soared.

The Elders of the major powers who had come for the Coronation Ceremony were all looking forward to the situation's escalation. Of course, almost everyone regarded the Inner Sect Disciple named Ye Chen as a monkey performing a good show.

What else could a mere Inner Sect Disciple be, if not a monkey, when he tried to confront the Taixuan Holy Lord himself.

"You are Ye Chen, right? I remember you — you are from a small place in the Azure Territory. After crossing through a hundred dynasties, you finally became a disciple of my Taixuan Holy Land…

"Now you are telling me that you want to renounce your identity as a disciple of my Taixuan Holy Land?"

At this time, a middle-aged man quietly sitting at the main seat on the platform spoke up.

His deep-as-the-sea eyes opened and one could see breathtaking divine rays of golden light flickering through them. The golden light changed into an aura and flowed around his figure as a terrifying pressure descended upon all those standing in the hall, showing his anger and majesty.

It was obvious that the person was a supreme master!

He was none other than the Taixuan Holy Lord, and as soon as he spoke up, the entire hall fell silent. The guests who came to observe the ceremony also quietened down.

Ye Chen felt a powerful aura suppress his being, and cold sweat dripped down his forehead. But even then, he wasn't going to be subdued! His confidence at this time couldn't be shaken.

"Holy Lord, I merely want to ask for justice for the Holy Maiden; I can't watch her fall into a pit of fire like this…"

Ye Chen's words were full of confidence and righteousness, backed by his dauntless spirit. While speaking, Ye Chen's gaze unconsciously fell upon a woman in front of him.

The woman had graceful and gorgeous features. With eyes that rippled like autumn water, and willow-like eyebrows, she was garbed in a green dress made of exquisite silk. Her bright, lovely face shimmered under the light.

Not a single speck of dust could be seen on her fluttering dress. Her ethereal and calm temperament was difficult to put into words. She was like a Fairy who had accidentally descended from the Ninth Heaven.

From beginning to end, her expression hadn't changed no matter what transpired in the hall.

"Pit of fire? What bold words…"

Hearing his words, the Taixuan Holy Lord's expression sank. It was at this time that a lot of people came to a realization, and their expressions turned weird, too.

Turned out that all the nonsense Ye Chen spewed was out of his feelings of dissatisfaction and indignation over another man stealing away the stunning Holy Maiden he had adored for a long time.

Although many other disciples were also jealous and unwilling to watch their Holy Maiden fall into the hands of an outsider, they didn't have the guts to bark it out in public like Ye Chen.

They weren't retarded like him!

After all, the identity of that Young Lord was so esteemed that not even the Taixuan Holy Lord dared to neglect him, nor show disrespect to him.

At this moment, the onlookers looked towards the youth who had been quietly sitting next to the Taixuan Holy Lord, drinking his tea without a care for anything that went on in front of him.

He was… Gu Changge!"""

# Mock characters based on the chapter
CHARACTERS = [
    {
        "name": "Ye Chen",
        "role": "protagonist",
        "visual_prompt": "young adult male, jet black short messy hair with side-swept bangs, deep amber eyes, fair skin, athletic build, wearing white inner sect disciple robes with silver trim, determined intense expression",
    },
    {
        "name": "Gu Changge",
        "role": "antagonist",
        "visual_prompt": "young adult male, long flowing silver-white hair, cold piercing violet eyes, pale ivory skin, tall elegant build, wearing luxurious dark purple and gold noble robes with intricate embroidery, calm indifferent expression",
    },
    {
        "name": "Taixuan Holy Lord",
        "role": "supporting",
        "visual_prompt": "middle-aged male, dark brown hair tied in a topknot, golden glowing eyes, warm bronze skin, imposing muscular build, wearing ornate golden and white holy lord ceremonial robes with dragon motifs, stern authoritative expression",
    },
    {
        "name": "Holy Maiden",
        "role": "supporting",
        "visual_prompt": "young adult female, long flowing black hair with jade hairpin, autumn water-like gentle brown eyes, porcelain skin, slim graceful build, wearing elegant green silk dress with fluttering sleeves, ethereal calm expression like a fairy",
    },
]


async def main():
    print("=" * 70)
    print("E-KONTE STORYBOARD TEST — Chapter 1: Young Lord, Gu Changge")
    print("=" * 70)

    characters_block = format_characters_block(CHARACTERS)
    print(f"\nCharacters:\n{characters_block}\n")

    prompt = STORYBOARD_PROMPT.format(
        characters_block=characters_block,
        chapter_text=CHAPTER_TEXT,
    )

    print(f"Prompt length: {len(prompt)} chars")
    print("Calling Gemini...\n")

    storyboard = await call_gemini_json(
        prompt,
        system_instruction=STORYBOARD_SYSTEM,
        max_tokens=32768,
    )

    # Handle various response shapes
    if not isinstance(storyboard, dict) or "scenes" not in storyboard:
        if isinstance(storyboard, list):
            storyboard = {"scenes": storyboard}
        else:
            print(f"ERROR: Unexpected response type: {type(storyboard)}")
            print(json.dumps(storyboard, indent=2)[:3000])
            return

    # Pretty print the full storyboard
    print("=" * 70)
    print("GENERATED E-KONTE STORYBOARD")
    print("=" * 70)
    print(json.dumps(storyboard, indent=2, ensure_ascii=False))

    # Save to file for review
    with open("test_storyboard_output.json", "w", encoding="utf-8") as f:
        json.dump(storyboard, f, indent=2, ensure_ascii=False)
    print(f"\nSaved to test_storyboard_output.json")

    # Analysis
    print("\n" + "=" * 70)
    print("ANALYSIS")
    print("=" * 70)

    scenes = storyboard.get("scenes", [])
    total_cuts = sum(len(s.get("cuts", s.get("shots", []))) for s in scenes)
    print(f"Episode title: {storyboard.get('episode_title', 'N/A')}")
    print(f"Emotional arc: {storyboard.get('emotional_arc', 'N/A')}")
    print(f"Scenes: {len(scenes)}")
    print(f"Total cuts: {total_cuts}")

    total_duration = 0
    print(f"\n{'Cut':<6} {'Type':<18} {'Camera':<14} {'Dur':>5} {'Beat':<18} {'Speaker':<20} {'Dialogue (preview)'}")
    print("-" * 120)

    for scene in scenes:
        sid = scene.get("scene_id", "?")
        mood = scene.get("mood", "?")
        trans = scene.get("transition_in", "?")
        print(f"\n  SCENE {sid} — {scene.get('setting', '?')[:50]} | mood={mood} | transition={trans}")
        print(f"  BGM: {scene.get('bgm_suggestion', 'N/A')[:60]}")

        for cut in scene.get("cuts", scene.get("shots", [])):
            cid = cut.get("cut_id", cut.get("shot_id", "?"))
            st = cut.get("shot_type", "?")
            cam = cut.get("camera_movement", "?")
            dur = cut.get("duration_sec", 0)
            beat = cut.get("emotional_beat", "?")
            total_duration += dur

            dialogue = cut.get("dialogue", {})
            speaker = dialogue.get("speaker", "?")
            text = dialogue.get("text", "")[:50]
            emotion = dialogue.get("emotion", "?")
            delivery = dialogue.get("delivery", "?")

            has_video_prompt = "Y" if cut.get("video_prompt") else "N"
            has_image_prompt = "Y" if cut.get("image_prompt") else "N"

            print(f"  {cid:<6} {st:<18} {cam:<14} {dur:>4.1f}s {beat:<18} {speaker:<20} \"{text}...\"")
            print(f"         emotion={emotion}, delivery={delivery}, img_prompt={'Y' if has_image_prompt else 'N'}, vid_prompt={'Y' if has_video_prompt else 'N'}")

    print(f"\nTotal duration: {total_duration:.1f}s ({int(total_duration//60)}:{int(total_duration%60):02d})")
    print(f"\nPacing check:")
    print(f"  Cuts: {total_cuts} (target: 8-12)")
    print(f"  Avg duration: {total_duration/max(total_cuts,1):.1f}s")

    # Check for missing fields
    missing = {"video_prompt": 0, "image_prompt": 0, "dialogue": 0, "emotional_beat": 0}
    for scene in scenes:
        for cut in scene.get("cuts", scene.get("shots", [])):
            if not cut.get("video_prompt"): missing["video_prompt"] += 1
            if not cut.get("image_prompt"): missing["image_prompt"] += 1
            if not cut.get("dialogue", {}).get("text"): missing["dialogue"] += 1
            if not cut.get("emotional_beat"): missing["emotional_beat"] += 1

    if any(v > 0 for v in missing.values()):
        print(f"\nMissing fields: {missing}")
    else:
        print(f"\nAll fields present!")

    # Word count check (13-word limit)
    print(f"\n{'=' * 70}")
    print("WORD COUNT CHECK (max 13 words per cut)")
    print(f"{'=' * 70}")
    violations = 0
    for scene in scenes:
        for cut in scene.get("cuts", scene.get("shots", [])):
            cid = cut.get("cut_id", "?")
            text = cut.get("dialogue", {}).get("text", "")
            words = len(text.split())
            status = "OK" if words <= 13 else "OVER"
            if words > 13:
                violations += 1
            print(f"  {cid:<6} {words:>2} words {'<<< VIOLATION' if words > 13 else ''}")
    if violations:
        print(f"\n  {violations} cuts exceed 13-word limit!")
    else:
        print(f"\n  All cuts within 13-word limit!")

    # Check for speaking mouth cues in video_prompt
    print(f"\n{'=' * 70}")
    print("SPEAKING ANIMATION CHECK")
    print(f"{'=' * 70}")
    for scene in scenes:
        for cut in scene.get("cuts", scene.get("shots", [])):
            cid = cut.get("cut_id", "?")
            d = cut.get("dialogue", {})
            is_onscreen = not d.get("is_offscreen", False) and not d.get("is_narration", False)
            vp = cut.get("video_prompt", "").lower()
            has_mouth_cue = any(w in vp for w in ["mouth", "jaw", "lip", "speak", "talk", "says", "word"])
            if is_onscreen:
                status = "HAS MOUTH CUE" if has_mouth_cue else "MISSING MOUTH CUE"
                print(f"  {cid:<6} on-screen dialogue -> {status}")
            else:
                print(f"  {cid:<6} offscreen/narration -> (no mouth cue needed)")


if __name__ == "__main__":
    asyncio.run(main())
