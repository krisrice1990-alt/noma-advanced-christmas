# Attribution and evidence

Base: [mnfjorge/hacs-nomaiq](https://github.com/mnfjorge/hacs-nomaiq), commit `be5af22` (GPL-3.0). Original garage-cover/light entity identifiers are preserved.

Community implementations consulted and adapted:

- [tszulc/hacs-nomaiq](https://github.com/tszulc/hacs-nomaiq), `bca9e8700bf6c261c29fbeee7d68ccde68ac6aeb`: snapshot/coordinator and humidity-device patterns.
- [bains9/hacs-nomaiq](https://github.com/bains9/hacs-nomaiq), `05f83925cd0662665d93f0f5fa9689162c196a30`: ceiling-fan controls, fan-light white indices, paired watering zones.
- [infovirtuel/hacs-nomaiq](https://github.com/infovirtuel/hacs-nomaiq), `da44ebaf1ff432a6c3967b3b35319ddd873161bc`: color-light exploration. Its hue-to-color_select write was not retained: the app uses packed 24-bit RGB.
- [lyntoo/ha-noma-iq](https://github.com/lyntoo/ha-noma-iq), `8b013bf1a93d37e7880ad9e19f40afb0a4aeb52e`: explicit AC model, mode and fan-speed mappings.
- [upstream PR #5](https://github.com/mnfjorge/hacs-nomaiq/pull/5): door/window contact status and battery mapping.
- goofee76 and gravyflex fork implementations: dehumidifier property corroboration.

The Android app was inspected for interoperability: package `com.canadiantire.noma`, version 6.9.1 (167). Catalogue definitions come from `supported_devices_info_prod.json` and the RGBIC entry in `Noma-field.json`. Relevant logic includes DeviceProperties, ColorPickerFragment, ExtensionsKt, ExperienceActionsViewModel, LightstripEditableProperties, ISourceLightstripImpl, CopilotSdkInteractor and StarConnect's Tuya adapter. Catalogue and property identifiers are documented; proprietary source and APK binaries are not included.

The decompilation is incomplete in some methods; uncertain protocol behavior is explicitly left pending instead of guessed. No vendor backend was probed and no account credentials were used for this build.
