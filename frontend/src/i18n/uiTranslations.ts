import { LanguageCode } from '../types';

export interface UiStrings {
  tagline: string;
  heroDesc: string;
  uploadCta: string;
  portalCta: string;
  citizenWelcome: string;
  citizenSubtitle: string;
  checkNewNotice: string;
}

export const UI_STRINGS: Record<LanguageCode, UiStrings> = {
  en: {
    tagline: 'Understand the Notice. Know What to Do.',
    heroDesc:
      'Millions of citizens miss pensions, scholarships, and welfare benefits because government notices arrive in complex English and technical codes. SAMJHAO turns any notice or SMS into simple, verified guidance in Tamil, Hindi, Odia, and English—with official government citations and human-in-the-loop safety.',
    uploadCta: 'Upload or Paste Notice Now',
    portalCta: 'Open Citizen Portal',
    citizenWelcome: 'Welcome to SAMJHAO Citizen Portal',
    citizenSubtitle:
      'Upload a photo, PDF, or SMS of any government notice. We explain what it means in simple words and guide you step-by-step.',
    checkNewNotice: 'Check a New Notice',
  },
  ta: {
    tagline: 'அறிவிப்பைப் புரிந்துகொள்ளுங்கள். அடுத்த கட்டத்தைத் தெரிந்துகொள்ளுங்கள்.',
    heroDesc:
      'கடினமான ஆங்கிலம் மற்றும் தொழில்நுட்பக் குறியீடுகளால் பலர் ஓய்வூதியம் மற்றும் நலத்திட்டங்களை இழக்கின்றனர். SAMJHAO அரசு அறிவிப்புகளை தமிழ், இந்தி, ஒடியா மற்றும் ஆங்கிலத்தில் எளிய வழிகாட்டுதலாக மாற்றுகிறது.',
    uploadCta: 'அறிவிப்பை பதிவேற்றவும் / ஒட்டவும்',
    portalCta: 'குடிமக்கள் போர்டல் திறக்கவும்',
    citizenWelcome: 'SAMJHAO குடிமக்கள் போர்டலுக்கு வரவேற்கிறோம்',
    citizenSubtitle:
      'எந்தவொரு அரசு அறிவிப்பின் புகைப்படம், PDF அல்லது SMS-ஐ பதிவேற்றவும். எளிய தமிழில் விளக்கமும் படிப்படியான வழிகாட்டுதலும் பெறலாம்.',
    checkNewNotice: 'புதிய அறிவிப்பைச் சரிபார்க்கவும்',
  },
  hi: {
    tagline: 'नोटिस को समझें। जानें कि अब क्या करना है।',
    heroDesc:
      'कठिन अंग्रेजी और तकनीकी शब्दों के कारण लाखों नागरिक पेंशन और छात्रवृत्ति लाभ खो देते हैं। SAMJHAO किसी भी सरकारी नोटिस या SMS को तमिल, हिंदी, उड़िया और अंग्रेजी में सरल व सत्यापित मार्गदर्शन में बदलता है।',
    uploadCta: 'नोटिस अपलोड या पेस्ट करें',
    portalCta: 'नागरिक पोर्टल खोलें',
    citizenWelcome: 'SAMJHAO नागरिक पोर्टल में आपका स्वागत है',
    citizenSubtitle:
      'किसी भी सरकारी नोटिस की फ़ोटो, PDF या SMS अपलोड करें। हम इसे आसान भाषा में समझाते हैं और कदम-दर-कदम मदद करते हैं।',
    checkNewNotice: 'नया नोटिस जांचें',
  },
  or: {
    tagline: 'ନୋଟିସ୍ ବୁଝନ୍ତୁ। କ’ଣ କରିବାକୁ ହେବ ଜାଣନ୍ତୁ।',
    heroDesc:
      'ଜଟିଳ ଇଂରାଜୀ ଏବଂ ବୈଷୟିକ ଶବ୍ଦ ଯୋଗୁଁ ଅନେକ ନାଗରିକ ପେନସନ୍ ଓ ଛାତ୍ରବୃତ୍ତି ହରାନ୍ତି। SAMJHAO ଯେକୌଣସି ସରକାରୀ ନୋଟିସ୍ କିମ୍ବା SMS କୁ ଓଡ଼ିଆ, ତାମିଲ, ହିନ୍ଦୀ ଏବଂ ଇଂରାଜୀରେ ସରଳ ମାର୍ଗଦର୍ଶନରେ ପରିଣତ କରେ।',
    uploadCta: 'ନୋଟିସ୍ ଅପଲୋଡ୍ କିମ୍ବା ପେଷ୍ଟ କରନ୍ତୁ',
    portalCta: 'ନାଗରିକ ପୋର୍ଟାଲ୍ ଖୋଲନ୍ତୁ',
    citizenWelcome: 'SAMJHAO ନାଗରିକ ପୋର୍ଟାଲକୁ ସ୍ୱାଗତ',
    citizenSubtitle:
      'ଯେକୌଣସି ସରକାରୀ ନୋଟିସ୍‌ର ଫଟୋ, PDF କିମ୍ବା SMS ଅପଲୋଡ୍ କରନ୍ତୁ। ଆମେ ସରଳ ଭାଷାରେ ବୁଝାଇବୁ ଏବଂ ପଦକ୍ଷେପ ଜଣାଇବୁ।',
    checkNewNotice: 'ନୂତନ ନୋଟିସ୍ ଯାଞ୍ଚ କରନ୍ତୁ',
  },
};
