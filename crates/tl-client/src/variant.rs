use godot::builtin::VariantType;
use godot::prelude::*;
use serde_json::{Map, Value};

pub fn to_variant(v: &Value) -> Variant {
    match v {
        Value::Null => Variant::nil(),
        Value::Bool(b) => b.to_variant(),
        Value::Number(n) => match n.as_i64() {
            Some(i) => i.to_variant(),
            None => n.as_f64().unwrap_or(0.0).to_variant(),
        },
        Value::String(s) => s.to_variant(),
        Value::Array(a) => a.iter().map(to_variant).collect::<VarArray>().to_variant(),
        // How the rest of the crate writes a drawn position.
        Value::Object(o) if o.len() == 1 && o.contains_key("Vector3") => {
            let at = |i: usize| v["Vector3"][i].as_f64().unwrap_or(0.0) as f32;
            Vector3::new(at(0), at(1), at(2)).to_variant()
        }
        Value::Object(_) => to_dict(v).to_variant(),
    }
}

pub fn to_dict(v: &Value) -> VarDictionary {
    let mut d = VarDictionary::new();
    for (k, v) in v.as_object().into_iter().flatten() {
        d.set(&k.to_variant(), &to_variant(v));
    }
    d
}

/// Vectors become `[x, y, z]` and quaternions `[x, y, z, w]`, as the shared types expect.
pub fn from_variant(v: &Variant) -> Value {
    match v.get_type() {
        VariantType::BOOL => v.to::<bool>().into(),
        VariantType::INT => v.to::<i64>().into(),
        VariantType::FLOAT => v.to::<f64>().into(),
        VariantType::VECTOR3 => {
            let p = v.to::<Vector3>();
            vec![p.x as f64, p.y as f64, p.z as f64].into()
        }
        VariantType::QUATERNION => {
            let q = v.to::<Quaternion>();
            vec![q.x as f64, q.y as f64, q.z as f64, q.w as f64].into()
        }
        VariantType::ARRAY => v.to::<VarArray>().iter_shared().map(|x| from_variant(&x)).collect(),
        VariantType::DICTIONARY => from_dict(&v.to::<VarDictionary>()),
        VariantType::NIL => Value::Null,
        _ => v.to_string().into(),
    }
}

pub fn from_dict(d: &VarDictionary) -> Value {
    Value::Object(d.iter_shared().map(|(k, v)| (k.to_string(), from_variant(&v))).collect::<Map<_, _>>())
}
