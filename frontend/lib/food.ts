// Illustrative photos, one per dish name, served by Unsplash (Unsplash License).
// They show the kind of dish, not the restaurant's own plate.
const PHOTOS: Record<string, string> = {
  "Crab Masala": "1655740242887-32105fab0601",
  "Fish Fry": "1765265432611-17d3f2da2d5d",
  "Prawn Curry": "1632660345494-9cc2607f89c2",
  "Grilled Chicken Bowl": "1668665771757-4d42737d295a",
  "Veg Thali (Coastal)": "1588644525273-f37b60d78512",
  "Veg Thali": "1727404679933-99daa2a7573a",
  "Millet Khichdi": "1630409349416-24884761a307",
  "Sprouts Chaat": "1582572358586-7cd1c5dbfa9e",
  "Paneer Tikka Salad": "1666001120694-3ebe8fd207be",
  "Hyderabadi Chicken Biryani": "1631515243349-e0cb75fb8d3a",
  "Quinoa Salad": "1623428187969-5da2dcea5ebf",
  "Veg Dum Biryani": "1642821373181-696a54913e93",
  "Gulab Jamun": "1695568180070-8b5acead5cf4",
  "Egg Biryani": "1591100497919-d3f8bab8ffab",
  "Paneer Biryani": "1691171047462-66025ecd5efc",
  "Mutton Biryani": "1633945274309-2c16c9682a8c",
  Rasmalai: "1694402594431-23c594be1745",
  "Mysore Masala Dosa": "1668236543090-82eba5ee5976",
  "Rava Upma": "1630409349197-b733a524b24e",
  "Masala Dosa": "1751560455942-f859f1215826",
  "Veg Manchurian": "1676976196632-d0f4be7af574",
  "Pav Bhaji": "1753357303396-704b5abe8945",
  "Bhel Puri": "1788618817416-77683bd32819",
  "Medu Vada": "1728508707623-56d3dca51187",
  "Lemon Rice": "1733414717545-1d7031befbcf",
  "Chilli Paneer": "1551881192-002e02ad3d87",
  "Veg Hakka Noodles": "1789990662414-f607ba6405f3",
  "Fruit Custard": "1638135613480-17dbc7fcd937",
  "Chocolate Brownie": "1624353365286-3f8d62daad51",
  "Chettinad Chicken": "1708782344490-9026aaa5eec7",
  "Idli Sambar": "1680359871322-aabe6b33eff5",
  "Schezwan Fried Rice": "1788603907442-253dd51b1aec",
  "Vada Pav": "1769030905851-c0e0a4fe5c51",
  Dabeli: "1591064101485-50e6c9e550ac",
  "Chicken Kathi Roll": "1626700051175-6818013e1d4f",
  "Kung Pao Chicken": "1605704922285-e82455dba38b",
  "Egg Fried Rice": "1609570324378-ec0c4c9b6ba8",
  "Pani Puri": "1708782340380-a1615fb5b250",
  "Peanut Chikki": "1772986207977-31f4d9a1b5f9",
  "Jeera Rice": "1733414717515-d997dafb7341",
  "Dal Makhani": "1789983665266-f1a6ea13b311",
  "Paneer Butter Masala": "1631452180519-c014fe946bc7",
  "Kadai Paneer": "1690401767645-595de0e0e5f8",
  "Chole Bhature": "1788602564560-9bcbf0f9acb6",
  "Aloo Paratha": "1708782343717-be4ea260249a",
  "Butter Chicken": "1708782341807-ed35fc16b4ea",
  "Rogan Josh": "1545247181-516773cae754",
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
