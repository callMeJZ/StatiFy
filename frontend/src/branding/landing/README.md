# Landing artwork

`landing-reference.png` is the supplied StatiFy landing-page mockup. All five
team members use their individual images in this folder. If an image is omitted,
the portrait component can fall back to a CSS crop from the mockup. The rest of
the landing page is built with real HTML components.

To replace a member, import their individual image in
`components/landing/LandingArtwork.tsx` and add an `image` property to that member
in `teamMembers`. Update their name, role, and description in the same entry.
The same asset is reused in the decorative placement and the team card.

The logo comes from the existing `branding/Statify Logo.png`. Icons reuse
`components/Icons.tsx`; the small decorative strokes are SVG/CSS.
