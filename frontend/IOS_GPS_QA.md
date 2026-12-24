# PawTrack iOS GPS QA

Use this checklist after deploying the frontend to Cloudflare.

## Requirements

- Frontend opens from an `https://` Cloudflare URL.
- API requests use `https://` URLs as well.
- iPhone has Location Services enabled.
- Safari or the installed PawTrack web app has location permission enabled.

## Safari Test

1. Open the Cloudflare PawTrack URL in iPhone Safari.
2. Log in.
3. Tap `Capturar` in the bottom bar.
4. Allow the camera when iOS asks, and confirm the rear camera appears.
5. Point at a dog or cat and tap the paw button.
6. Allow location permission when iOS asks.
7. Confirm `Buscando ubicación...` finishes and `Capturar` becomes available.
8. Finish the catch and confirm the result card shows your photo.
9. Refuse the camera or location once, and confirm the message explains how to turn it on.

## Installed Web App Test

1. In Safari, add PawTrack to the home screen.
2. Open PawTrack from the home-screen icon.
3. Repeat the `Capturar` test.
4. If iOS blocks permission, confirm the app shows a clear Spanish fallback message.
5. Confirm a catch stays blocked without a location, and that **Localizar** retries it.

## Expected Results

- iOS does not request location automatically when the screen loads.
- GPS starts only after taking the photo or tapping `Localizar`.
- If the first location attempt times out, PawTrack tries again before showing an error.
- If GPS is unavailable, denied, or too slow, the catch screen explains why and offers a retry. Coordinates can no longer be typed in.
- Android and desktop behavior still auto-locates on page load.
