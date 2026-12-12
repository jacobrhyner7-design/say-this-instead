"""The one brand voice for Say This Instead reels (brand spec v1, section 8): calm, low, unhurried.
ElevenLabs premade voice set in config.json brand.voice_id. Returns the mp3 path, or None if no key."""
import json, os, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cfg():
    return json.load(open(os.path.join(ROOT, "config.json"))).get("brand", {})


def tts(text, out_mp3):
    key = os.environ.get("ELEVENLABS_API_KEY")
    b = cfg()
    if not key or not b.get("voice_id"):
        return None
    body = json.dumps({"text": text, "model_id": b.get("voice_model", "eleven_multilingual_v2"),
                       "voice_settings": b.get("voice_settings", {"stability": 0.6, "similarity_boost": 0.8,
                                                                  "style": 0.1, "use_speaker_boost": True,
                                                                  "speed": 0.97})}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{b['voice_id']}?output_format=mp3_44100_128",
                                 data=body, headers={"xi-api-key": key, "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        open(out_mp3, "wb").write(r.read())
    return out_mp3 if os.path.getsize(out_mp3) > 1000 else None


def voice_info():
    key = os.environ.get("ELEVENLABS_API_KEY")
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/voices/{cfg()['voice_id']}", headers={"xi-api-key": key})
    with urllib.request.urlopen(req, timeout=30) as r:
        v = json.load(r)
    return {"name": v.get("name"), "labels": v.get("labels"), "category": v.get("category")}
