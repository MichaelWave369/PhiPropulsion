"""Small, non-pickled NPZ simulation output with input limits."""
import io
import zipfile
import hashlib
import numpy as np


def pack(field):
    if (type(field) is not np.ndarray or field.dtype!=np.float64 or field.ndim!=2 or
            min(field.shape)<1 or max(field.shape)>512 or not np.isfinite(field).all()):
        raise ValueError("Unsupported field")
    out=io.BytesIO()
    np.savez_compressed(out,field_m=field)
    raw=out.getvalue()
    return raw,hashlib.sha256(raw).hexdigest()


def unpack(raw,expected):
    if type(raw) is not bytes or len(raw)>3_000_000 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("Field bytes absent, oversized or changed")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            if len(infos)!=1 or infos[0].filename!="field_m.npy" or infos[0].file_size>2_098_000:
                raise ValueError("Unsupported archive")
        with np.load(io.BytesIO(raw),allow_pickle=False) as arr:
            field=arr["field_m"]
    except (zipfile.BadZipFile,KeyError,OSError) as exc:
        raise ValueError("Malformed NPZ") from exc
    pack(field)
    return field
