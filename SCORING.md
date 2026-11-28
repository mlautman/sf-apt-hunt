# Scoring one listing

Read `taste.md` first. It holds Mike's likes and dislikes and beats the defaults below.

Open every file in the listing's `photo_files` at full size, one by one. Do not use contact sheets or thumbnails.

Score each item 1-10:
- light: natural light, window size, exposure
- condition: updated vs dated finishes, wear, cleanliness
- character: real hardwood, period details, layout, ceiling height
- kitchen
- bath (use null if no bath photo)

Then set:
- red_flags: list, from wall-to-wall carpet, drop ceiling, basement or garden-level feel,
  awkward layout, fisheye or heavily edited photos, vinyl or laminate floors, busy street
- staged: "none", "virtual" (furniture added to real photos) or "render" (AI or 3D, room not shown as is)
- interior_photos: count of real interior photos
- overall: holistic 1-10, not an average. Cap at 5 if interior_photos < 2 or staged is "render".
- hero_photo: index into photo_files of the photo that best shows the place
- summary: two sentences on look and feel
- pros, cons: one line each

Return only JSON:
{"id": ..., "url": ..., "light": n, "condition": n, "character": n, "kitchen": n, "bath": n,
 "red_flags": [], "staged": "...", "interior_photos": n, "overall": n, "hero_photo": n,
 "summary": "...", "pros": "...", "cons": "..."}
