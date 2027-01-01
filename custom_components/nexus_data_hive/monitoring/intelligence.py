import asyncio


def locate(path, addresses):
    """Run only on an executor thread. Never send addresses to a web service."""
    if not path.is_file():
        return {}, "Add GeoLite2-City.mmdb to your Home Assistant config directory"
    import maxminddb
    from maxminddb.errors import InvalidDatabaseError

    result = {}
    try:
        with maxminddb.open_database(str(path)) as reader:
            for ip in addresses:
                row = reader.get(ip) or {}
                country = row.get("country", {}).get("iso_code")
                location = row.get("location", {})
                if country and "latitude" in location and "longitude" in location:
                    result[ip] = (
                        country,
                        round(location["latitude"], 1),
                        round(location["longitude"], 1),
                    )
    except (OSError, ValueError, TypeError, InvalidDatabaseError, AttributeError):
        return {}, "Cannot read city database"
    return result, "Offline city lookup · approximate"


async def watchdog():
    async def probe(name, ip):
        loop = asyncio.get_running_loop()
        start = loop.time()
        try:
            async with asyncio.timeout(4):
                _, writer = await asyncio.open_connection(ip, 443)
                writer.close()
                return [name, round((loop.time() - start) * 1000, 1)]
        except (OSError, TimeoutError):
            return [name, None]

    return await asyncio.gather(
        probe("Cloudflare", "1.1.1.1"),
        probe("Google", "8.8.8.8"),
        probe("Quad9", "9.9.9.9"),
    )
