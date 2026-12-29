Sleepscreen Stats

Shows your reading stats on the sleep screen.

Every time the reader goes to sleep, this plugin turns WiFi on, downloads
the image published by your fork of github.com/fgovoni/sleepscreen-stats
and saves it as /sleep.bmp. The sleep screen then shows it right away.

Setup:

1. Copy this folder to /plugins/sleepscreen-stats on the SD card.
2. Edit config.json: image_url must be the sleep.bmp address of your own
   fork, https://<your-user>.github.io/sleepscreen-stats/sleep.bmp
3. Settings > Connectivity > Plugins: Enabled.
4. Settings > Display > Sleep Screen: Custom.
5. Save a WiFi network on the reader.

Notes:

- The download needs battery at 20% or more and a saved network in range.
  When it fails, the previous /sleep.bmp stays.
- The numbers come from CrossPoint Sync. They only change after the reader
  syncs (Sync Progress, or Sync On Sleep) and the image is rebuilt, every
  30 minutes. So the screen shows the state of the previous sync.
- The image is public and holds numbers only, never the book title.
