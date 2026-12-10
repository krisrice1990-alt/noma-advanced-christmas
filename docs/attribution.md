# Attribution and evidence

The Christmas backend originates in [the original NOMA Advanced Christmas integration](https://github.com/krisrice1990-alt/noma-cloud/tree/d2c9097). The public README credits the source projects directly; this page preserves the more detailed audit trail.

Base: [mnfjorge/hacs-nomaiq](https://github.com/mnfjorge/hacs-nomaiq), commit `be5af22` (GPL-3.0). Original garage-cover/light entity identifiers are preserved.

Community implementations consulted and adapted:

- [tszulc/hacs-nomaiq](https://github.com/tszulc/hacs-nomaiq), `bca9e8700bf6c261c29fbeee7d68ccde68ac6aeb`: snapshot/coordinator and humidity-device patterns.
- [bains9/hacs-nomaiq](https://github.com/bains9/hacs-nomaiq), `05f83925cd0662665d93f0f5fa9689162c196a30`: ceiling-fan controls, fan-light white indices, paired watering zones.
- [infovirtuel/hacs-nomaiq](https://github.com/infovirtuel/hacs-nomaiq), `da44ebaf1ff432a6c3967b3b35319ddd873161bc`: color-light exploration. Its hue-to-color_select write was not retained: the app uses packed 24-bit RGB.
- [lyntoo/ha-noma-iq](https://github.com/lyntoo/ha-noma-iq), `8b013bf1a93d37e7880ad9e19f40afb0a4aeb52e`: explicit AC model, mode and fan-speed mappings.
- [williamcadev/hacs-nomaiq](https://github.com/williamcadev/hacs-nomaiq) and its [upstream PR #5](https://github.com/mnfjorge/hacs-nomaiq/pull/5): door/window contact status and battery mapping.
- [goofee76/hacs-nomaiq](https://github.com/goofee76/hacs-nomaiq) and [gravyflex/noma-iq-homeassistant](https://github.com/gravyflex/noma-iq-homeassistant): dehumidifier property corroboration.
- [M-underscore-at/hacs-nomaiq](https://github.com/M-underscore-at/hacs-nomaiq): additional humidity-device and property-driven switch implementation reviewed during the model audit; no specific code import is claimed for this reference.

Runtime dependency: [rewardone/ayla-iot-unofficial](https://github.com/rewardone/ayla-iot-unofficial), the Ayla cloud client used by the iQ backend.

The Android app was inspected for interoperability: package `com.canadiantire.noma`, version 6.9.1 (167). Catalogue definitions come from `supported_devices_info_prod.json` and the RGBIC entry in `Noma-field.json`. Relevant logic includes DeviceProperties, ColorPickerFragment, ExtensionsKt, ExperienceActionsViewModel, LightstripEditableProperties, ISourceLightstripImpl, CopilotSdkInteractor and StarConnect's Tuya adapter. Catalogue and property identifiers are documented; proprietary source and APK binaries are not included.

The decompilation is incomplete in some methods; uncertain protocol behavior is explicitly left pending instead of guessed. The iQ model expansion was validated without a live iQ account or devices. Separate live Christmas verification is documented in the corresponding changes; this attribution does not claim physical validation of the iQ catalogue.
