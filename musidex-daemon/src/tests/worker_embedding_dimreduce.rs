use super::*;
use crate::domain::entity::{Music, Tag, TagKey, Vector};
use crate::domain::worker_embedding_dimreduce::{needs_reembed, EmbeddingReduceWorker};
use anyhow::Result;
use tinyrand::Rand;

#[test_log::test(tokio::test)]
pub async fn test_dimreduce() -> Result<()> {
    let db = mk_db().await?;

    let db = db.clone();
    let mut c = db.get().await;

    let mut randd = tinyrand::xorshift::Xorshift::default();
    for _ in 0..40 {
        let music = Music::mk(&c)?;

        let mut vec = Vec::with_capacity(200);
        for _ in 0..200 {
            vec.push(randd.next_u64() as f32 / u64::MAX as f32);
        }

        Tag::insert_silent(
            &c,
            Tag::new_vector(music, TagKey::FullEmbedding, Vector(vec)),
        )?;
    }

    assert!(needs_reembed(&c)?);

    let tags = Tag::by_key(&c, &TagKey::FullEmbedding)?;
    for tag in tags {
        log::info!("{:?}", tag.vector);
    }
    EmbeddingReduceWorker::step(&mut c)?;

    let tags = Tag::by_key(&c, &TagKey::Embedding)?;

    for tag in tags {
        log::info!("{:?}", tag.vector);
    }

    Ok(())
}

/// Runs the PCA on a real library: `PCA_DB=/path/to/db.db cargo test pca_on_real_db -- --ignored --nocapture`
#[test]
#[ignore]
fn pca_on_real_db() -> Result<()> {
    let path = std::env::var("PCA_DB").expect("set PCA_DB");
    let c = rusqlite::Connection::open(path)?;
    let mut vectors: Vec<Vector> = Tag::by_key(&c, &TagKey::FullEmbedding)?
        .into_iter()
        .filter_map(|t| t.vector)
        .collect();
    let n = vectors.len();
    let t = std::time::Instant::now();
    crate::domain::worker_embedding_dimreduce::pca(&mut vectors)?;
    println!("pca on {} vectors took {:?}", n, t.elapsed());
    if let Ok(out) = std::env::var("PCA_OUT") {
        // raw little-endian f32, n x 64, for checking against another implementation
        let bytes: Vec<u8> = vectors.iter().flat_map(|v| v.0.iter().flat_map(|x| x.to_le_bytes())).collect();
        std::fs::write(out, bytes)?;
    }
    assert!(vectors.iter().all(|v| v.0.len() == 64 && v.0.iter().all(|x| x.is_finite())));
    Ok(())
}
