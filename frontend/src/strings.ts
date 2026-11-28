// UI text that follows the session language (or / hi / en; English until a language is chosen).
// Odia and Hindi strings: have a native speaker check before the demo.
export type Lang = 'en' | 'or' | 'hi'
type L<T = string> = Record<Lang, T>

export const STR = {
  // header, general
  startOver: { en: 'Start over', or: 'ପୁଣି ଆରମ୍ଭ କରନ୍ତୁ', hi: 'फिर से शुरू करें' },
  listenAgain: { en: 'Listen again', or: 'ପୁଣି ଶୁଣନ୍ତୁ', hi: 'फिर से सुनें' },
  handsFree: { en: 'Hands-free (mic opens by itself)', or: 'ହାତ ଲଗାଇବା ଦରକାର ନାହିଁ (ମାଇକ୍ ନିଜେ ଖୁଲିବ)', hi: 'बिना हाथ लगाए (माइक अपने आप खुलेगा)' },
  loading: { en: 'Loading…', or: 'ଲୋଡ୍ ହେଉଛି…', hi: 'लोड हो रहा है…' },
  retry: { en: 'Try again', or: 'ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ', hi: 'फिर कोशिश करें' },
  dismiss: { en: 'Tap to close', or: 'ବନ୍ଦ କରିବାକୁ ଟାପ୍ କରନ୍ତୁ', hi: 'बंद करने के लिए दबाएँ' },

  // progress
  steps: {
    en: ['Start', 'Problem', 'Details', 'Check', 'Done'],
    hi: ['शुरू', 'समस्या', 'जानकारी', 'जाँच', 'पूरा'],
    or: ['ଆରମ୍ଭ', 'ସମସ୍ୟା', 'ବିବରଣୀ', 'ଯାଞ୍ଚ', 'ସମ୍ପୂର୍ଣ୍ଣ'],
  } satisfies L<string[]>,
  stepLine: { en: 'Step {n} of 5 – {label}', or: 'ଧାପ {n} / 5 – {label}', hi: 'चरण {n} / 5 – {label}' },
  progress: { en: 'Progress', or: 'ଅଗ୍ରଗତି', hi: 'प्रगति' },
  cancelled: { en: 'Cancelled', or: 'ବାତିଲ୍ ହୋଇଛି', hi: 'रद्द किया गया' },
  cancelledHelp: {
    en: 'Press “Start over” to begin again.',
    or: '“ପୁଣି ଆରମ୍ଭ କରନ୍ତୁ” ବଟନ୍ ଦବାନ୍ତୁ।',
    hi: 'दोबारा शुरू करने के लिए “फिर से शुरू करें” दबाएँ।',
  },

  // mic
  micIdle: { en: 'Tap to speak', or: 'କହିବା ପାଇଁ ଟାପ୍ କରନ୍ତୁ', hi: 'बोलने के लिए दबाएँ' },
  micListening: { en: 'Listening… tap to stop', or: 'ଶୁଣୁଛି… ବନ୍ଦ କରିବାକୁ ଟାପ୍ କରନ୍ତୁ', hi: 'सुन रहे हैं… रोकने के लिए दबाएँ' },
  micThinking: { en: 'Understanding…', or: 'ବୁଝୁଛି…', hi: 'समझ रहे हैं…' },
  micSpeaking: { en: 'Speaking… tap to stop', or: 'କହୁଛି… ବନ୍ଦ କରିବାକୁ ଟାପ୍ କରନ୍ତୁ', hi: 'बोल रहे हैं… रोकने के लिए दबाएँ' },
  micHold: { en: 'or hold the button while you talk', or: 'ବା କହିବା ସମୟରେ ବଟନ୍ ଧରି ରଖନ୍ତୁ', hi: 'या बोलते समय बटन दबाए रखें' },

  // typing box, samples, transcript
  typeHere: { en: 'Or type here', or: 'ବା ଏଠାରେ ଲେଖନ୍ତୁ', hi: 'या यहाँ लिखें' },
  typePlaceholder: { en: 'Type your answer', or: 'ଆପଣଙ୍କ ଉତ୍ତର ଲେଖନ୍ତୁ', hi: 'अपना जवाब लिखें' },
  send: { en: 'Send', or: 'ପଠାନ୍ତୁ', hi: 'भेजें' },
  trySample: { en: 'Try a sample', or: 'ନମୁନା ଚେଷ୍ଟା କରନ୍ତୁ', hi: 'नमूना आज़माएँ' },
  sampleHelp: {
    en: 'Each press plays the next line of the scripted conversation.',
    or: 'ପ୍ରତ୍ୟେକ ଥର ଦାବିଲେ ନମୁନା କଥାବାର୍ତ୍ତାର ପରବର୍ତ୍ତୀ ଧାଡ଼ି ଚାଲିବ।',
    hi: 'हर बार दबाने पर नमूना बातचीत की अगली पंक्ति चलेगी।',
  },
  sampleOdia: { en: 'Play Odia sample', or: 'ଓଡ଼ିଆ ନମୁନା ଚଲାନ୍ତୁ', hi: 'ओड़िया नमूना चलाएँ' },
  sampleHinglish: { en: 'Play Hinglish sample', or: 'ହିଙ୍ଗଲିଶ୍ ନମୁନା ଚଲାନ୍ତୁ', hi: 'हिंग्लिश नमूना चलाएँ' },
  showSaid: { en: 'Show what I said', or: 'ମୁଁ କ’ଣ କହିଲି ଦେଖନ୍ତୁ', hi: 'मैंने क्या कहा, देखें' },
  nothingYet: { en: 'Nothing yet.', or: 'ଏପର୍ଯ୍ୟନ୍ତ କିଛି ନାହିଁ।', hi: 'अभी कुछ नहीं।' },
  you: { en: 'You', or: 'ଆପଣ', hi: 'आप' },
  noSpeech: { en: '(no speech)', or: '(କିଛି ଶୁଣାଗଲା ନାହିଁ)', hi: '(कुछ सुनाई नहीं दिया)' },
  understood: { en: 'What I understood', or: 'ମୁଁ ଯାହା ବୁଝିଲି', hi: 'जो मैं समझा' },

  // final screen
  notSubmitted: {
    en: 'Not submitted yet — you must submit it yourself using one of the options below.',
    or: 'ଏପର୍ଯ୍ୟନ୍ତ ଦାଖଲ ହୋଇନାହିଁ — ତଳ ବିକଳ୍ପ ମାଧ୍ୟମରେ ଆପଣ ନିଜେ ଦାଖଲ କରନ୍ତୁ।',
    hi: 'अभी जमा नहीं हुई है — नीचे दिए किसी विकल्प से आप खुद जमा करें।',
  },
  downloadPdf: { en: 'Download PDF', or: 'PDF ଡାଉନଲୋଡ୍ କରନ୍ତୁ', hi: 'PDF डाउनलोड करें' },
  pdfBusy: { en: 'Preparing PDF…', or: 'PDF ପ୍ରସ୍ତୁତ ହେଉଛି…', hi: 'PDF तैयार हो रही है…' },
  letterOr: { en: 'Complaint (Odia)', or: 'ଅଭିଯୋଗ (ଓଡ଼ିଆ)', hi: 'शिकायत (ओड़िया)' },
  letterEn: { en: 'Complaint (English)', or: 'ଅଭିଯୋଗ (ଇଂରାଜୀ)', hi: 'शिकायत (अंग्रेज़ी)' },
  copy: { en: 'Copy text', or: 'ଲେଖା କପି କରନ୍ତୁ', hi: 'टेक्स्ट कॉपी करें' },
  copied: { en: 'Copied', or: 'କପି ହେଲା', hi: 'कॉपी हो गया' },
  copyFailed: { en: 'Copy failed - select the text', or: 'କପି ହେଲାନି - ଲେଖା ଚୟନ କରନ୍ତୁ', hi: 'कॉपी नहीं हुआ - टेक्स्ट चुनें' },
  whereToSubmit: { en: 'Where to submit', or: 'କେଉଁଠାରେ ଦାଖଲ କରିବେ', hi: 'कहाँ जमा करें' },
  routesPending: {
    en: 'Submission routes are being verified',
    or: 'ଦାଖଲ ବିକଳ୍ପ ଯାଞ୍ଚ ଚାଲିଛି',
    hi: 'जमा करने के विकल्पों की जाँच हो रही है',
  },
  open: { en: 'Open', or: 'ଖୋଲନ୍ତୁ', hi: 'खोलें' },
  source: { en: 'Source', or: 'ଉତ୍ସ', hi: 'स्रोत' },
} satisfies Record<string, L<string | string[]>>

export const SLOT_LABEL: Record<string, L> = {
  category: { en: 'Problem', or: 'ସମସ୍ୟା', hi: 'समस्या' },
  village: { en: 'Village', or: 'ଗାଁ', hi: 'गाँव' },
  block: { en: 'Block', or: 'ବ୍ଲକ୍', hi: 'ब्लॉक' },
  district: { en: 'District', or: 'ଜିଲ୍ଲା', hi: 'ज़िला' },
  duration: { en: 'Since', or: 'କେତେ ଦିନରୁ', hi: 'कब से' },
  landmark: { en: 'Landmark', or: 'ଚିହ୍ନ', hi: 'पहचान' },
  people_affected: { en: 'People affected', or: 'ପ୍ରଭାବିତ ଲୋକ', hi: 'प्रभावित लोग' },
  name: { en: 'Name', or: 'ନାମ', hi: 'नाम' },
  phone: { en: 'Phone', or: 'ଫୋନ୍', hi: 'फ़ोन' },
}

// Same names as backend app/flow/text.py CAT.
export const CATEGORY: Record<string, L> = {
  water: { en: 'Water', hi: 'पानी', or: 'ପାଣି' },
  roads: { en: 'Road', hi: 'सड़क', or: 'ରାସ୍ତା' },
  streetlights: { en: 'Streetlight', hi: 'सड़क की बत्ती', or: 'ରାସ୍ତା ଆଲୋକ' },
  electricity: { en: 'Electricity', hi: 'बिजली', or: 'ବିଜୁଳି' },
  drainage: { en: 'Drainage', hi: 'नाली', or: 'ନାଳୀ' },
  other: { en: 'Civic', hi: 'नागरिक सुविधा', or: 'ନାଗରିକ ସେବା' },
}

// Toast text per error_code (server codes plus the few the app makes up: MIC_BLOCKED, OFFLINE, SERVER, UNKNOWN).
const ERRORS: Record<string, L> = {
  NO_SPEECH: {
    en: "I didn't hear anything. Please speak again.",
    or: 'କିଛି ଶୁଣାଗଲା ନାହିଁ। ଦୟାକରି ପୁଣି କୁହନ୍ତୁ।',
    hi: 'कुछ सुनाई नहीं दिया। कृपया फिर से बोलें।',
  },
  STT_BAD_AUDIO: {
    en: "I couldn't use that recording. Please speak again or type.",
    or: 'ସେହି ରେକର୍ଡିଂ ବ୍ୟବହାର କରିପାରିଲି ନାହିଁ। ପୁଣି କୁହନ୍ତୁ ବା ଲେଖନ୍ତୁ।',
    hi: 'वह रिकॉर्डिंग काम नहीं आई। फिर से बोलें या लिखें।',
  },
  STT_AUTH: {
    en: "The speech service isn't available. Please type instead.",
    or: 'କଥା ଚିହ୍ନଟ ସେବା ଉପଲବ୍ଧ ନାହିଁ। ଦୟାକରି ଲେଖନ୍ତୁ।',
    hi: 'बोली पहचानने की सेवा अभी उपलब्ध नहीं है। कृपया लिखें।',
  },
  STT_BUSY: {
    en: 'The service is busy. Please try again in a moment.',
    or: 'ସେବା ବ୍ୟସ୍ତ ଅଛି। କିଛି ସମୟ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',
    hi: 'सेवा व्यस्त है। थोड़ी देर में फिर कोशिश करें।',
  },
  STT_ERROR: {
    en: 'Speech service problem. Please type instead.',
    or: 'କଥା ଚିହ୍ନଟରେ ସମସ୍ୟା ହେଲା। ଦୟାକରି ଲେଖନ୍ତୁ।',
    hi: 'बोली पहचानने में समस्या आई। कृपया लिखें।',
  },
  LLM_INVALID: {
    en: "I didn't understand that. Please say it again.",
    or: 'ମୁଁ ବୁଝିପାରିଲି ନାହିଁ। ଦୟାକରି ପୁଣି କୁହନ୍ତୁ।',
    hi: 'समझ नहीं आया। कृपया फिर से कहें।',
  },
  RATE_LIMITED: {
    en: 'Too many requests, please wait a minute.',
    or: 'ବହୁତ ଅନୁରୋଧ ହୋଇଗଲା, ଦୟାକରି ଏକ ମିନିଟ୍ ଅପେକ୍ଷା କରନ୍ତୁ।',
    hi: 'बहुत ज़्यादा अनुरोध हो गए, कृपया एक मिनट रुकें।',
  },
  MIC_BLOCKED: {
    en: 'The microphone is blocked. Allow it in your browser, or type below.',
    or: 'ମାଇକ୍ରୋଫୋନ୍ ବନ୍ଦ ଅଛି। ବ୍ରାଉଜରରେ ଅନୁମତି ଦିଅନ୍ତୁ, ବା ତଳେ ଲେଖନ୍ତୁ।',
    hi: 'माइक्रोफ़ोन बंद है। ब्राउज़र में अनुमति दें, या नीचे लिखें।',
  },
  SESSION_NOT_FOUND: {
    en: 'Your session expired, so I started a new one.',
    or: 'ଆପଣଙ୍କ ସେସନ୍ ସରିଗଲା, ତେଣୁ ନୂଆ ଆରମ୍ଭ କଲି।',
    hi: 'आपका सत्र खत्म हो गया, इसलिए नया शुरू किया है।',
  },
  OFFLINE: {
    en: 'No internet — your answers are saved.',
    or: 'ଇଣ୍ଟରନେଟ୍ ନାହିଁ — ଆପଣଙ୍କ ଉତ୍ତର ସୁରକ୍ଷିତ ଅଛି।',
    hi: 'इंटरनेट नहीं है — आपके जवाब सुरक्षित हैं।',
  },
  SERVER: {
    en: "Can't reach the server. Please try again in a moment.",
    or: 'ସର୍ଭର ସହ ସଂଯୋଗ ହେଉନାହିଁ। କିଛି ସମୟ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',
    hi: 'सर्वर से संपर्क नहीं हो पा रहा। थोड़ी देर में फिर कोशिश करें।',
  },
  UNKNOWN: {
    en: 'Something went wrong. Please try again.',
    or: 'କିଛି ଭୁଲ୍ ହେଲା। ଦୟାକରି ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',
    hi: 'कुछ गड़बड़ हुई। कृपया फिर कोशिश करें।',
  },
}

export const toLang = (language: string | null): Lang => (language === 'or' || language === 'hi' ? language : 'en')

/** Toast text for an error code, or null when the code should stay silent (the app just falls back). */
export function errorText(code: string, language: string | null): string | null {
  if (code === 'STREAMING_UNAVAILABLE') return null
  return (ERRORS[code] ?? ERRORS.UNKNOWN)[toLang(language)]
}
