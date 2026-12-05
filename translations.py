from typing import NamedTuple

localized_messages = {
    "en": {
        "unsupported_content": "Sorry, I can only process voice messages.",
        "changed_language": "Your language has been changed to \'{language}\'.",
        "language_not_supported": "Sorry, I can't process messages in \'{language}\' yet.",
        "header": "TRANSCRIPTION",
        "actions_prompt": "What should I do with this transcription?",
        "correct_button": "Correct",
        "summarize_button": "Summarize",
        "translate_button": "Translate",
        "correct_header": "CORRECTION",
        "summarize_header": "SUMMARY",
        "translate_header": "TRANSLATION",
        "translate_menu_prompt": "Which language should I translate it into?",
        "translate_menu_button": "Choose language",
        "translate_menu_section": "Languages",
        "choice_not_recognized": "Choice not recognized. Tap one of the buttons under the transcription.",
        "context_not_found": "It seems I forgot already about that message. Please send it again.",
        "action_failed": "Sorry, something went wrong. Please try again in a moment.",
        "empty_transcription": "I could not hear any words in this voice note.",
        "voice_note_unreadable": "I can't hear this voice note. Please try recording it again.",
        "too_many_messages": "You have sent a lot of messages in the last hour. I will answer again in a little while.",
        "voice_note_too_long": "This voice note is too long: I can transcribe up to {minutes} minutes.",
    },
    "it": {
        "unsupported_content": "Mi dispiace, posso elaborare solo messaggi vocali.",
        "changed_language": "La tua lingua è stata cambiata in \'{language}\'.",
        "language_not_supported": "Mi dispiace, non posso ancora elaborare messaggi in \'{language}\'.",
        "header": "TRASCRIZIONE",
        "actions_prompt": "Cosa faccio con questa trascrizione?",
        "correct_button": "Correggi",
        "summarize_button": "Riassumi",
        "translate_button": "Traduci",
        "correct_header": "CORREZIONE",
        "summarize_header": "RIASSUNTO",
        "translate_header": "TRADUZIONE",
        "translate_menu_prompt": "In che lingua la traduco?",
        "translate_menu_button": "Scegli la lingua",
        "translate_menu_section": "Lingue",
        "choice_not_recognized": "Scelta non riconosciuta. Tocca uno dei bottoni sotto la trascrizione.",
        "context_not_found": "Sembra che abbia già dimenticato quel messaggio. Per favore invialo di nuovo.",
        "action_failed": "Mi dispiace, qualcosa è andato storto. Riprova tra poco.",
        "empty_transcription": "Non ho sentito parole in questo vocale.",
        "voice_note_unreadable": "Non riesco a sentire questo vocale. Prova a registrarlo di nuovo.",
        "too_many_messages": "Hai mandato molti messaggi nell'ultima ora. Ti risponderò di nuovo tra un po'.",
        "voice_note_too_long": "Questo vocale è troppo lungo: posso trascrivere fino a {minutes} minuti.",
    },
    "es": {
        "unsupported_content": "Lo siento, solo puedo procesar mensajes de voz.",
        "changed_language": "Tu idioma ha sido cambiado a \'{language}\'.",
        "language_not_supported": "Lo siento, no puedo procesar mensajes en \'{language}\' aún.",
        "header": "TRANSCRIPCIÓN",
        "actions_prompt": "¿Qué hago con esta transcripción?",
        "correct_button": "Corregir",
        "summarize_button": "Resumir",
        "translate_button": "Traducir",
        "correct_header": "CORRECCIÓN",
        "summarize_header": "RESUMEN",
        "translate_header": "TRADUCCIÓN",
        "translate_menu_prompt": "¿A qué idioma la traduzco?",
        "translate_menu_button": "Elegir idioma",
        "translate_menu_section": "Idiomas",
        "choice_not_recognized": "Opción no reconocida. Toca uno de los botones debajo de la transcripción.",
        "context_not_found": "Parece que ya olvidé ese mensaje. Por favor envíalo de nuevo.",
        "action_failed": "Lo siento, algo salió mal. Inténtalo de nuevo en un momento.",
        "empty_transcription": "No he oído ninguna palabra en esta nota de voz.",
        "voice_note_unreadable": "No consigo oír esta nota de voz. Prueba a grabarla de nuevo.",
        "too_many_messages": "Has enviado muchos mensajes en la última hora. "
                             "Te responderé de nuevo dentro de un rato.",
        "voice_note_too_long": "Esta nota de voz es demasiado larga: puedo transcribir hasta {minutes} minutos.",
    },
    "pt": {
        "unsupported_content": "Desculpe, só consigo processar mensagens de voz.",
        "changed_language": "Seu idioma foi alterado para \'{language}\'.",
        "language_not_supported": "Desculpe, ainda não consigo processar mensagens em \'{language}\'.",
        "header": "TRANSCRIÇÃO",
        "actions_prompt": "O que faço com esta transcrição?",
        "correct_button": "Corrigir",
        "summarize_button": "Resumir",
        "translate_button": "Traduzir",
        "correct_header": "CORREÇÃO",
        "summarize_header": "RESUMO",
        "translate_header": "TRADUÇÃO",
        "translate_menu_prompt": "Para qual idioma eu traduzo?",
        "translate_menu_button": "Escolher idioma",
        "translate_menu_section": "Idiomas",
        "choice_not_recognized": "Escolha não reconhecida. Toque em um dos botões abaixo da transcrição.",
        "context_not_found": "Parece que já esqueci daquela mensagem. Por favor, envie-a novamente.",
        "action_failed": "Desculpe, algo deu errado. Tente de novo daqui a pouco.",
        "empty_transcription": "Não ouvi nenhuma palavra neste áudio.",
        "voice_note_unreadable": "Não consigo ouvir este áudio. Tente gravá-lo de novo.",
        "too_many_messages": "Você enviou muitas mensagens na última hora. Volto a responder daqui a pouco.",
        "voice_note_too_long": "Este áudio é longo demais: consigo transcrever até {minutes} minutos.",
    },
    "fr": {
        "unsupported_content": "Désolé, je ne peux traiter que les messages vocaux.",
        "changed_language": "Votre langue a été changée en \'{language}\'.",
        "language_not_supported": "Désolé, je ne peux pas encore traiter les messages en \'{language}\'.",
        "header": "TRANSCRIPTION",
        "actions_prompt": "Que dois-je faire de cette transcription ?",
        "correct_button": "Corriger",
        "summarize_button": "Résumer",
        "translate_button": "Traduire",
        "correct_header": "CORRECTION",
        "summarize_header": "RÉSUMÉ",
        "translate_header": "TRADUCTION",
        "translate_menu_prompt": "Dans quelle langue je la traduis ?",
        "translate_menu_button": "Choisir la langue",
        "translate_menu_section": "Langues",
        "choice_not_recognized": "Choix non reconnu. Touchez l'un des boutons sous la transcription.",
        "context_not_found": "Il semble que j'ai déjà oublié ce message. Veuillez le renvoyer.",
        "action_failed": "Désolé, quelque chose s'est mal passé. Réessayez dans un instant.",
        "empty_transcription": "Je n'ai entendu aucun mot dans ce message vocal.",
        "voice_note_unreadable": "Je n'arrive pas à entendre ce message vocal. Essayez de l'enregistrer à nouveau.",
        "too_many_messages": "Vous avez envoyé beaucoup de messages au cours de la dernière heure. "
                             "Je vous répondrai à nouveau d'ici peu.",
        "voice_note_too_long": "Ce message vocal est trop long : je peux transcrire jusqu'à {minutes} minutes.",
    },
    "de": {
        "unsupported_content": "Entschuldigung, ich kann nur Sprachnachrichten verarbeiten.",
        "changed_language": "Ihre Sprache wurde auf \'{language}\' geändert.",
        "language_not_supported": "Entschuldigung, ich kann Nachrichten in \'{language}\' noch nicht verarbeiten.",
        "header": "TRANSKRIPTION",
        "actions_prompt": "Was soll ich mit dieser Transkription machen?",
        "correct_button": "Korrigieren",
        "summarize_button": "Zusammenfassen",
        "translate_button": "Übersetzen",
        "correct_header": "KORREKTUR",
        "summarize_header": "ZUSAMMENFASSUNG",
        "translate_header": "ÜBERSETZUNG",
        "translate_menu_prompt": "In welche Sprache soll ich sie übersetzen?",
        "translate_menu_button": "Sprache wählen",
        "translate_menu_section": "Sprachen",
        "choice_not_recognized": "Auswahl nicht erkannt. Tippen Sie auf eine der Schaltflächen unter der "
                                 "Transkription.",
        "context_not_found": "Es scheint, als hätte ich diese Nachricht bereits vergessen. Bitte senden Sie sie "
                             "erneut.",
        "action_failed": "Entschuldigung, etwas ist schiefgelaufen. Bitte versuchen Sie es gleich noch einmal.",
        "empty_transcription": "Ich habe in dieser Sprachnachricht keine Worte gehört.",
        "voice_note_unreadable": "Ich kann diese Sprachnachricht nicht hören. Bitte nehmen Sie sie noch einmal auf.",
        "too_many_messages": "Sie haben in der letzten Stunde viele Nachrichten gesendet. "
                             "Ich antworte Ihnen in Kürze wieder.",
        "voice_note_too_long": "Diese Sprachnachricht ist zu lang: Ich kann bis zu {minutes} Minuten transkribieren.",
    },
}

DEFAULT_LANGUAGE = 'it'


class Language(NamedTuple):
    name: str  # in English, as the model is told it in the translation prompt
    label: str  # how the language names itself, with a flag, as the translation menu lists it


# Every supported language, in the order of the translation menu. Each one has a block in `localized_messages`.
LANGUAGES = {
    'it': Language('Italian', '🇮🇹 Italiano'),
    'en': Language('English', '🇬🇧 English'),
    'es': Language('Spanish', '🇪🇸 Español'),
    'pt': Language('Brazilian Portuguese', '🇵🇹 Português'),
    'fr': Language('French', '🇫🇷 Français'),
    'de': Language('German', '🇩🇪 Deutsch'),
}

# A sender's language before they choose one, from the country calling code their WhatsApp id starts with: the
# countries where one supported language is the main one. Codes shared by several supported languages
# (Switzerland 41, Belgium 32, Luxembourg 352, Cameroon 237) are left out, so those senders get the default
# language until they write which one they want. The longest matching code wins, so +1 787 (Puerto Rico) is Spanish
# while the rest of +1 is English.
COUNTRY_CALLING_CODE_LANGUAGES = {
    # English
    '1': 'en', '44': 'en', '353': 'en', '61': 'en', '64': 'en', '27': 'en', '234': 'en', '233': 'en', '254': 'en',
    '256': 'en', '263': 'en', '260': 'en', '265': 'en', '267': 'en',
    # Italian
    '39': 'it', '378': 'it', '379': 'it',
    # Portuguese
    '55': 'pt', '351': 'pt', '244': 'pt', '258': 'pt', '238': 'pt', '245': 'pt', '239': 'pt', '670': 'pt',
    # Spanish
    '34': 'es', '52': 'es', '54': 'es', '56': 'es', '57': 'es', '58': 'es', '51': 'es', '53': 'es', '591': 'es',
    '593': 'es', '595': 'es', '598': 'es', '502': 'es', '503': 'es', '504': 'es', '505': 'es', '506': 'es',
    '507': 'es', '240': 'es', '1787': 'es', '1939': 'es', '1809': 'es', '1829': 'es', '1849': 'es',
    # French
    '33': 'fr', '377': 'fr', '221': 'fr', '223': 'fr', '224': 'fr', '225': 'fr', '226': 'fr', '227': 'fr',
    '228': 'fr', '229': 'fr', '241': 'fr', '242': 'fr', '243': 'fr', '261': 'fr', '509': 'fr', '262': 'fr',
    '590': 'fr', '594': 'fr', '596': 'fr', '687': 'fr', '689': 'fr',
    # German
    '49': 'de', '43': 'de', '423': 'de',
}
LONGEST_CALLING_CODE = max(len(code) for code in COUNTRY_CALLING_CODE_LANGUAGES)


def language_for_wa_id(wa_id: str) -> str:
    for length in range(LONGEST_CALLING_CODE, 0, -1):
        language = COUNTRY_CALLING_CODE_LANGUAGES.get(wa_id[:length])
        if language:
            return language
    return DEFAULT_LANGUAGE


def language_name(language_iso: str) -> str:
    """The English name of a language, for a prompt; the default language's for an unknown code."""
    return LANGUAGES.get(language_iso, LANGUAGES[DEFAULT_LANGUAGE]).name


def get_localized_message(language_iso: str, message_key: str, **kwargs) -> str:
    language_messages = localized_messages.get(language_iso, localized_messages[DEFAULT_LANGUAGE])
    if message_key not in language_messages:
        raise ValueError(f"Message key \'{message_key}\' not found in localized messages for "
                         f"language \'{language_iso}\'")
    return language_messages[message_key].format(**kwargs)


def check_supported_language(iso_code: str, current_language: str) -> tuple[bool, str]:
    """(whether the language asked for is supported, the reply): in that language if so, else in the current one."""
    if iso_code in localized_messages:
        return True, get_localized_message(iso_code, 'changed_language', language=LANGUAGES[iso_code].label)
    return False, get_localized_message(current_language, 'language_not_supported', language=iso_code)
