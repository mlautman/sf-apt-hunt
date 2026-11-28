# Scoring one listing

Read `taste.md` first. It holds Mike's likes and dislikes and beats the defaults below.

Open every file in the listing's `score_photo_files`, one by one. They are 800 px copies made for scoring. Do not use contact sheets.

Score each item 1-10:
- light: natural light, window size, exposure
- condition: updated vs dated finishes, wear, cleanliness
- character: real hardwood, period details, layout, ceiling height
- kitchen
- bath

Use null for kitchen or bath when no photo shows it.

Also read the listing's `details` text (amenities and description). Set:
- washer_dryer: "in_unit", "shared", "none" or "unknown". Use the text and the photos.
- parking: "garage", "street", "none", "other" or "unknown"
- outdoor: "private" (balcony, deck, own yard), "shared" (shared yard or roof), "none" or "unknown"

Then set:
- red_flags: list, from wall-to-wall carpet, drop ceiling, basement or garden-level feel,
  awkward layout, fisheye or heavily edited photos, vinyl or laminate floors, busy street
- furniture_in_photos: true if the rooms in the photos are furnished (real or virtual furniture), false if empty
- staged: "none", "virtual" (furniture added to real photos) or "render" (AI or 3D, room not shown as is)
- interior_photos: count of real interior photos
- overall: holistic 1-10, not an average. Apply taste.md as it says: firm rules fully, leanings as small nudges.
  Cap at 5 if interior_photos < 2, staged is "render", or washer_dryer is not "in_unit"
  ("unknown" caps at 6). Add up to +1 for a garage and up to +1 for private outdoor space. Apply the caps last.
- hero_photo: index into score_photo_files of the photo that best shows the place
- summary: two sentences on look and feel
- pros, cons: one line each

Return only JSON:
{"id": ..., "url": ..., "light": n, "condition": n, "character": n, "kitchen": n, "bath": n,
 "red_flags": [], "washer_dryer": "...", "parking": "...", "outdoor": "...", "staged": "...", "furniture_in_photos": true, "interior_photos": n, "overall": n, "hero_photo": n,
 "summary": "...", "pros": "...", "cons": "..."}
