// UI text that must follow the session language (or / hi / en). Odia and Hindi strings: have a native speaker check before the demo.
type Text = { en: string; or: string; hi: string }

export const STR = {
  rateLimited: {
    en: 'Too many requests, please wait a minute.',
    or: 'ବହୁତ ଅନୁରୋଧ ହୋଇଗଲା, ଦୟାକରି ଏକ ମିନିଟ୍ ଅପେକ୍ଷା କରନ୍ତୁ।',
    hi: 'बहुत ज़्यादा अनुरोध हो गए, कृपया एक मिनट रुकें।',
  },
  notSubmitted: {
    en: 'Not submitted yet — you must submit it yourself using one of the options below.',
    or: 'ଏପର୍ଯ୍ୟନ୍ତ ଦାଖଲ ହୋଇନାହିଁ — ତଳ ବିକଳ୍ପ ମାଧ୍ୟମରେ ଆପଣ ନିଜେ ଦାଖଲ କରନ୍ତୁ।',
    hi: 'अभी जमा नहीं हुई है — नीचे दिए किसी विकल्प से आप खुद जमा करें।',
  },
  downloadPdf: { en: 'Download PDF', or: 'PDF ଡାଉନଲୋଡ୍ କରନ୍ତୁ', hi: 'PDF डाउनलोड करें' },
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
} satisfies Record<string, Text>

export type Lang = keyof Text

export const toLang = (language: string | null): Lang => (language === 'or' || language === 'hi' ? language : 'en')
