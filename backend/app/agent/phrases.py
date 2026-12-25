"""The lines the app says itself, in the language the chat is in.

The model's words follow the user's language on request; these are written by code and have to match.
"""

_ENGLISH = {
    "ask": "\n\nReply **yes** to place this order (₹{total}), or tell me what to change.",
    "order": "{items} from {restaurant}, ₹{total}. Reply **yes** to place it.",
    "here": "Here is your order: ",
    "placed": "Order placed with {restaurant}: {items}. Total ₹{total}, arriving in about {eta} minutes. "
    "Order id {order_id}.",
    "declined": "Okay, nothing was ordered. Your cart is as it was.",
    "stale": "That preview is no longer current. Ask me for a new one.",
    "changed": "Your cart or that preview changed, so nothing was ordered. Please check the new total.\n\n",
    "not_placed": "I could not place the order. {reason}",
    "again": "{reason} Nothing has been ordered yet. Reply **yes** again to place it for ₹{total}.",
    "no_order": "I could not prepare that order. {reason}",
    "suits": "{reason} These suit it, and they fit your diet and allergies:\n{dishes}\n\n"
    "Tell me which one you'd like, or ask for something else.",
    "none_suit": "I could not find anything open near you that fits your diet and allergies right now.",
    "nothing_added": "\n\nNothing has been added to your cart. Tell me if you want it.",
    "unverified": "\n\nI could not match {amounts} to any menu, so please don't rely on that.",
    "nothing_waiting": "\n\nNothing is waiting for a yes, and nothing has been ordered. {reason}",
    "too_long": "\n\nI stopped after too many steps. Tell me how to narrow it down.",
    "refusal": "I can't help with that one. Ask me about food instead.",
}

_HINGLISH = {
    "ask": "\n\nOrder place karne ke liye **haan** likhiye (₹{total}), ya bataiye kya badalna hai.",
    "order": "{restaurant} se {items}, ₹{total}. Place karne ke liye **haan** likhiye.",
    "here": "Aapka order: ",
    "placed": "{restaurant} se order place ho gaya: {items}. Total ₹{total}, lagbhag {eta} minute mein pahunchega. "
    "Order id {order_id}.",
    "declined": "Theek hai, kuch order nahi kiya. Aapka cart waisa hi hai.",
    "stale": "Woh preview purana ho gaya hai. Naya preview maang lijiye.",
    "changed": "Cart ya preview badal gaya, isliye kuch order nahi hua. Naya total check kar lijiye.\n\n",
    "not_placed": "Order place nahi ho paya. {reason}",
    "again": "{reason} Abhi kuch order nahi hua. ₹{total} ka order place karne ke liye ek baar aur **haan** likhiye.",
    "no_order": "Yeh order tayyar nahi ho paya. {reason}",
    "suits": "Abhi ke time aur mausam ke hisaab se yeh achha rahega, aur aapke diet aur allergy ke liye theek hai:\n"
    "{dishes}\n\nBataiye kaunsa chahiye, ya kuch aur maang lijiye.",
    "none_suit": "Abhi aapke paas kuch khula nahi mila jo aapke diet aur allergy ke liye theek ho.",
    "nothing_added": "\n\nAbhi cart mein kuch add nahi hua hai. Chahiye to bataiye.",
    "unverified": "\n\n{amounts} kisi menu mein nahi mila, isliye us par bharosa mat kijiye.",
    "nothing_waiting": "\n\nAbhi kuch confirm karne ko nahi hai, aur kuch order nahi hua. {reason}",
    "too_long": "\n\nBahut steps ho gaye, isliye main ruk gaya. Thoda aur saaf bataiye.",
    "refusal": "Isme main madad nahi kar sakta. Khane ke baare mein poochhiye.",
}


def line(language: str | None, key: str, **values) -> str:
    table = _HINGLISH if (language or "").startswith("Hinglish") else _ENGLISH
    return table[key].format(**values)
