(function () {
    const config = window.SUPABASE_CONFIG || {};
    const client = window.supabase && config.url && config.publishableKey
        ? window.supabase.createClient(config.url, config.publishableKey)
        : null;
    window.loadSupabaseBookingData = async function () {
        if (!client) return { configured: false };

        try {
            // Falls back to the legacy columns if the long-stay discount migration has not been applied yet
            let propertiesQuery = await client.from('booking_properties').select('id, base_nightly_price, minimum_stay, maximum_stay, long_stay_min_nights, long_stay_discount_percent');
            if (propertiesQuery.error) {
                propertiesQuery = await client.from('booking_properties').select('id, base_nightly_price, minimum_stay, maximum_stay');
            }
            const [dailyPrices, unavailable] = await Promise.all([
                client.from('nightly_prices').select('property_id, night_date, nightly_price'),
                client.from('public_unavailable_periods').select('property_id, start_date, end_date')
            ]);
            const properties = propertiesQuery;
            const failed = [properties, dailyPrices, unavailable].find(result => result.error);
            if (failed) throw failed.error;

            const snapshot = {
                properties: properties.data,
                dailyPrices: dailyPrices.data,
                unavailable: unavailable.data,
                updatedAt: new Date().toISOString()
            };
            return { configured: true, stale: false, ...snapshot };
        } catch (error) {
            console.error('Lettura Supabase non riuscita:', error);
            return { configured: true, stale: true, error };
        }
    };
})();