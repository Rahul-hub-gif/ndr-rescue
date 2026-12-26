LANGS = ["en", "hinglish", "hi", "ta"]
TEXT = {
    "stop_hint": ["(Reply STOP to stop messages.)", "(Message band karne ke liye STOP likhein.)", "(संदेश बंद करने के लिए STOP लिखें।)", "(செய்திகளை நிறுத்த STOP என அனுப்பவும்.)"],
    'start_CUSTOMER_NOT_REACHABLE': ['We could not reach you for your delivery. Which day and time (morning, afternoon or evening) suits you?', 'Delivery ke time aap se contact nahi ho paya. Kis din aur kab (subah, dopahar, shaam) bhejein?', 'डिलीवरी के समय आपसे संपर्क नहीं हो पाया। किस दिन और कब (सुबह, दोपहर, शाम) भेजें?', 'டெலிவரியின் போது உங்களைத் தொடர்பு கொள்ள முடியவில்லை. எந்த நாள், எந்த நேரம் (காலை, மதியம், மாலை) அனுப்பலாம்?'],
    'start_FUTURE_DELIVERY_REQUESTED': ['You asked for delivery later. Which day and time suits you?', 'Aapne baad mein delivery maangi thi. Kis din aur kab bhejein?', 'आपने बाद में डिलीवरी माँगी थी। किस दिन और कब भेजें?', 'பின்னர் டெலிவரி கேட்டீர்கள். எந்த நாள், எந்த நேரம் அனுப்பலாம்?'],
    'start_ADDRESS_ISSUE': ['We could not find your address. Please send house number, landmark and pincode.', 'Aapka address nahi mila. House number, landmark aur pincode bhejiye.', 'आपका पता नहीं मिला। मकान नंबर, लैंडमार्क और पिनकोड भेजिए।', 'உங்கள் முகவரி கிடைக்கவில்லை. வீட்டு எண், அடையாளம், பின்கோடு அனுப்புங்கள்.'],
    'start_COD_NOT_READY': ['Cash was not ready for your order. Would you like to pay online, or choose another day?', 'Cash ready nahi tha. Online pay karenge ya doosra din chunenge?', 'नकद तैयार नहीं था। ऑनलाइन भुगतान करेंगे या दूसरा दिन चुनेंगे?', 'பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்துகிறீர்களா, அல்லது வேறு நாளா?'],
    'start_CUSTOMER_REFUSED': ['Your order was marked as refused. Do you still want it?', 'Aapka order refused mark hua hai. Kya aapko abhi chahiye?', 'आपका ऑर्डर अस्वीकार दर्ज हुआ है। क्या आपको अभी चाहिए?', 'உங்கள் ஆர்டர் மறுக்கப்பட்டதாக பதிவாகியுள்ளது. இன்னும் வேண்டுமா?'],
    'reminder': ['Reminder: your parcel is waiting. Please reply so we can deliver it.', 'Reminder: aapka parcel ruka hua hai. Please reply karein.', 'याद दिला दें: आपका पार्सल रुका हुआ है। कृपया जवाब दें।', 'நினைவூட்டல்: உங்கள் பார்சல் காத்திருக்கிறது. பதில் அனுப்புங்கள்.'],
    'confirm_reattempt': ['Deliver on {date}, {slot}. Is that correct?', '{date} ko {slot} slot mein delivery. Sahi hai?', '{date} को {slot} स्लॉट में डिलीवरी। सही है?', '{date} அன்று {slot} நேரத்தில் டெலிவரி. சரியா?'],
    'confirm_address': ['New address: {address}. Is that correct?', 'Naya address: {address}. Sahi hai?', 'नया पता: {address}। सही है?', 'புதிய முகவரி: {address}. சரியா?'],
    'confirm_prepaid': ['Switch this order to online payment?', 'Is order ko online payment mein badal dein?', 'इस ऑर्डर को ऑनलाइन भुगतान में बदल दें?', 'இந்த ஆர்டரை ஆன்லைன் கட்டணமாக மாற்றலாமா?'],
    'confirm_rto': ['Should we return this order to the seller?', 'Order seller ko wapas bhej dein?', 'क्या ऑर्डर विक्रेता को वापस भेज दें?', 'ஆர்டரை விற்பனையாளருக்குத் திருப்பி அனுப்பலாமா?'],
    'done': ['Done, your request is recorded. Thank you.', 'Ho gaya, aapki request record ho gayi. Dhanyavaad.', 'हो गया, आपका अनुरोध दर्ज हो गया। धन्यवाद।', 'முடிந்தது, உங்கள் கோரிக்கை பதிவு செய்யப்பட்டது. நன்றி.'],
    'to_ops': ['Our team will contact you about this.', 'Hamari team aapse is baare mein contact karegi.', 'हमारी टीम इस बारे में आपसे संपर्क करेगी।', 'எங்கள் குழு உங்களைத் தொடர்பு கொள்ளும்.'],
    'opted_out': ['You will not receive further messages.', 'Ab aapko koi message nahi aayega.', 'अब आपको कोई संदेश नहीं आएगा।', 'இனி உங்களுக்கு செய்திகள் வராது.'],
    'polite_close': ['Sorry for the trouble. Our team can help if you need. Goodbye.', 'Pareshani ke liye maaf kijiye. Zaroorat ho toh hamari team madad karegi.', 'परेशानी के लिए क्षमा करें। ज़रूरत हो तो हमारी टीम मदद करेगी।', 'சிரமத்திற்கு மன்னிக்கவும். தேவைப்பட்டால் எங்கள் குழு உதவும்.'],
    'no_promise': ['I cannot offer refunds, discounts or free delivery. I can book a re-attempt or a return.', 'Refund, discount ya free delivery main nahi de sakta. Dobara delivery ya return kar sakte hain.', 'मैं रिफ़ंड, छूट या मुफ़्त डिलीवरी नहीं दे सकता। दोबारा डिलीवरी या वापसी हो सकती है।', 'பணத்தைத் திருப்புதல், தள்ளுபடி அல்லது இலவச டெலிவரி தர இயலாது. மறு டெலிவரி அல்லது ரிட்டர்ன் செய்யலாம்.'],
    'redirect': ['I can only help with this delivery. When should we deliver it?', 'Main sirf is delivery mein madad kar sakta hoon. Kab bhejein?', 'मैं सिर्फ़ इस डिलीवरी में मदद कर सकता हूँ। कब भेजें?', 'இந்த டெலிவரிக்கு மட்டுமே உதவ முடியும். எப்போது அனுப்பலாம்?'],
    'already_closed': ['This request is already closed.', 'Yeh request band ho chuki hai.', 'यह अनुरोध बंद हो चुका है।', 'இந்தக் கோரிக்கை முடிக்கப்பட்டது.'],
    'ask_again': ['Okay, what would you like instead?', 'Theek hai, phir kya karna hai?', 'ठीक है, फिर क्या करना है?', 'சரி, வேறு என்ன செய்ய வேண்டும்?'],
    'ask_day': ['Which day?', 'Kis din?', 'किस दिन?', 'எந்த நாள்?'],
    'ask_slot': ['Morning, afternoon or evening?', 'Subah, dopahar ya shaam?', 'सुबह, दोपहर या शाम?', 'காலை, மதியம் அல்லது மாலை?'],
    'no_sunday': ['We do not deliver on Sunday. Which other day?', 'Sunday ko delivery nahi hoti. Kaunsa aur din?', 'रविवार को डिलीवरी नहीं होती। कौन सा और दिन?', 'ஞாயிறு டெலிவரி இல்லை. வேறு எந்த நாள்?'],
    'bad_pincode': ['That pincode does not work. Please send the correct 6-digit pincode.', 'Yeh pincode sahi nahi hai. Sahi 6 digit pincode bhejiye.', 'यह पिनकोड सही नहीं है। सही 6 अंकों का पिनकोड भेजिए।', 'இந்த பின்கோடு சரியில்லை. சரியான 6 இலக்க பின்கோடு அனுப்புங்கள்.'],
    'ask_address': ['Please send the full address with house number and pincode.', 'House number aur pincode ke saath poora address bhejiye.', 'मकान नंबर और पिनकोड के साथ पूरा पता भेजिए।', 'வீட்டு எண், பின்கோடுடன் முழு முகவரி அனுப்புங்கள்.'],
}

def say(key, lang, **kw):
    return TEXT[key][LANGS.index(lang)].format(**kw)
