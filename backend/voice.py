# VOICE: turns a spoken question into text
#
# INPUT : a sound recording from the microphone (WAV)
# OUTPUT: the question as text, in the language that was spoken
#
# After this, the text goes the same way as a typed question.
# The recording is sent to OpenAI, but we don't save it

from openai import OpenAI

from config import VOICE_MODEL

# These words help the model to hear farming words correctly
FARMING_WORDS = ["நெல்", "மானியம்", "பயிர் கடன்", "விதை", "திட்டம்", "பம்ப்செட்",
                 "paddy", "subsidy", "crop loan", "pumpset", "5 HP", "SC/ST", "TNAU"]


def voice_to_text(sound):
    """Return the spoken question as text. Empty text means nothing was heard."""
    reply = OpenAI().audio.transcriptions.create(
        model=VOICE_MODEL,
        file=("question.wav", sound),                                    # a name, so OpenAI knows it is WAV
        prompt="A farmer in Tamil Nadu asks about paddy farming schemes.",
        extra_body={"languages": ["ta", "en"], "keywords": FARMING_WORDS},
    )
    return reply.text.strip()
