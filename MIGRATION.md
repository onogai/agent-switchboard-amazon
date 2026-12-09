# Production migration

The native R1.3 package does not use the historical schema-v2 installer, staged replacement commands or legacy service layout. Production migration and preservation of existing Registry contracts and grants are handled by the separately reviewed Switchboard migration procedure. This package owns only the optional `config/proxy-url` file; sessions and cookies are in memory. Do not execute legacy cutover commands against the new installer.
