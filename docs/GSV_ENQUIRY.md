# Draft enquiry to the Geological Survey of Victoria

[Resources Victoria contact directory](https://resources.vic.gov.au/about-us/contact-us) · [gsv_info@deeca.vic.gov.au](mailto:gsv_info@deeca.vic.gov.au)

**Subject** — BORES and BORESG identifiers and permitted aggregate use

Dear Geological Survey of Victoria team,

We are preparing a study of public borehole evidence in Mornington Peninsula Shire. We would like to use the Victorian open-data WFS layers BORES and BORESG to calculate aggregate site counts, densities and spatial coverage. We would suppress small groups and publish no point coordinates, individual identifiers, bore logs or property-level results.

Could you please confirm the following, or direct us to the responsible custodian and current documentation?

1. **Permitted use.** The [BORESG metadata](https://metashare.maps.vic.gov.au/geonetwork/srv/api/records/e29e7f24-94f5-5324-8fde-ca145f7a565c/formatters/sdm-html?root=div-sdm) lists CC BY 4.0 and says coal or groundwater boreholes cannot be supplied to external clients. Does this restriction apply to the open BORES or BORESG WFS layers, temporary internal processing, or publication of the aggregates described above? Are affected records already excluded? If further exclusions are required, which documented fields, codes and filters should we use before acquisition?
2. **Site identity.** Does SITEID refer to the same site in both layers? Can identifiers be reused or reassigned, and which values indicate unknown or invalid sites? When multiple BORES records share a SITEID and coordinates, what do they represent? Is counting them once per site appropriate?
3. **Row identity.** Does the top-level GeoJSON feature ID reliably identify a single BORES row across requests within a release? Does it change between releases? Is there a preferred unique field or supported server ordering for retrieving every row?

A public reference or data dictionary covering these points would help us document the method and comply with any applicable conditions.

Thank you for your assistance.
