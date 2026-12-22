// Illustrative photos, one per dish name, served by Unsplash (Unsplash License).
// They show the kind of dish, not the restaurant's own plate.
const PHOTOS: Record<string, string> = {
  "Crab Masala": "1668236534990-73c4ed23043c",
  "Fish Fry": "1765265432611-17d3f2da2d5d",
  "Prawn Curry": "1632660345494-9cc2607f89c2",
  "Grilled Chicken Bowl": "1668665771757-4d42737d295a",
  "Veg Thali (Coastal)": "1742281257687-092746ad6021",
  "Veg Thali": "1680993032090-1ef7ea9b51e5",
  "Millet Khichdi": "1630409349416-24884761a307",
  "Sprouts Chaat": "1582572358586-7cd1c5dbfa9e",
  "Paneer Tikka Salad": "1567188040759-fb8a883dc6d8",
  "Hyderabadi Chicken Biryani": "1631515243349-e0cb75fb8d3a",
  "Quinoa Salad": "1623428187969-5da2dcea5ebf",
  "Veg Dum Biryani": "1630409346824-4f0e7b080087",
  "Gulab Jamun": "1695568180070-8b5acead5cf4",
  "Egg Biryani": "1631451680425-642e782583ac",
  "Paneer Biryani": "1563379091339-03b21ab4a4f8",
  "Mutton Biryani": "1716550781939-beb7d7247aae",
  Rasmalai: "1694402594431-23c594be1745",
  "Mysore Masala Dosa": "1668236543090-82eba5ee5976",
  "Rava Upma": "1630409349197-b733a524b24e",
  "Masala Dosa": "1751560455942-f859f1215826",
  "Veg Manchurian": "1676976196632-d0f4be7af574",
  "Pav Bhaji": "1753357303396-704b5abe8945",
  "Bhel Puri": "1788618817416-77683bd32819",
  "Medu Vada": "1728508707623-56d3dca51187",
  "Lemon Rice": "1733414717545-1d7031befbcf",
  "Chilli Paneer": "1567188040759-fb8a883dc6d8",
  "Veg Hakka Noodles": "1789990662414-f607ba6405f3",
  "Fruit Custard": "1593238379750-0d112811252e",
  "Chocolate Brownie": "1624353365286-3f8d62daad51",
  "Chettinad Chicken": "1708782344490-9026aaa5eec7",
  "Idli Sambar": "1632104667384-06f58cb7ad44",
  "Schezwan Fried Rice": "1788603907442-253dd51b1aec",
  "Vada Pav": "1769030905851-c0e0a4fe5c51",
  Dabeli: "1591064101485-50e6c9e550ac",
  "Chicken Kathi Roll": "1626700051175-6818013e1d4f",
  "Kung Pao Chicken": "1776729851079-686daa8ff9aa",
  "Egg Fried Rice": "1609570324378-ec0c4c9b6ba8",
  "Pani Puri": "1708782340380-a1615fb5b250",
  "Peanut Chikki": "1772984962612-1173533f8eb6",
  "Jeera Rice": "1733414717515-d997dafb7341",
  "Dal Makhani": "1755090154817-58d9d36ec988",
  "Paneer Butter Masala": "1631452180519-c014fe946bc7",
  "Kadai Paneer": "1631452180539-96aca7d48617",
  "Chole Bhature": "1788602564560-9bcbf0f9acb6",
  "Aloo Paratha": "1708783741187-ff1d081d87da",
  "Butter Chicken": "1772730064970-a7b2735c93b9",
  "Rogan Josh": "1603496987351-f84a3ba5ec85",
};

export const baseName = (dish: string) => dish.replace(/\s*\((Regular|Large|Combo|Special)\)$/, "");

/** A cover photo for each restaurant card: one of its own dishes, repeating a photo as little as possible. */
export function covers(restaurants: { dishes: { name: string }[] }[]): string[] {
  const used = new Map<string | null, number>();
  return restaurants.map(({ dishes }) => {
    const uses = (name: string) => used.get(photo(name, 1, 1)) ?? 0;
    const best = dishes.map((d) => d.name).sort((a, b) => uses(a) - uses(b))[0] ?? "";
    used.set(photo(best, 1, 1), uses(best) + 1);
    return best;
  });
}

export function photo(dish: string, width: number, height: number): string | null {
  const id = PHOTOS[baseName(dish)];
  return id ? `https://images.unsplash.com/photo-${id}?w=${width}&h=${height}&fit=crop&q=70&auto=format` : null;
}
