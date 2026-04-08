select
    run_id,
    fetched_at_utc,
    snapshot_date,
    source_url,
    license_key,
    source_objectid,
    source_crs,
    attribute_hash,
    geometry_hash,
    record_hash,
    cast(geometry_geojson as varchar) as geometry_geojson,
    cast(properties_json as varchar) as properties_json,
    objectid,
    id_kab,
    id_prov,
    badan_usaha,
    jenis_izin,
    kode_jnskom,
    kode_golongan,
    kode_wil,
    komoditas,
    lokasi,
    luas_sk,
    nama_kab,
    nama_usaha,
    nama_prov,
    sk_iup,
    pejabat,
    pulau,
    generasi,
    kode_wiup,
    cnc,
    kegiatan,
    tgl_akhir,
    tgl_berlaku,
    case
        when tgl_akhir is not null
        then epoch_ms(cast(tgl_akhir as bigint))::date
    end as tgl_akhir_date,
    case
        when tgl_berlaku is not null
        then epoch_ms(cast(tgl_berlaku as bigint))::date
    end as tgl_berlaku_date
from {{ source('raw', 'iup_features') }}
