use std::time::Duration;

use anyhow::{Context, Result};
use rusqlite::Connection;

use crate::domain::entity::{Tag, TagKey, Vector};
use crate::infrastructure::db::Db;

pub struct EmbeddingReduceWorker {
    db: Db,
}

impl EmbeddingReduceWorker {
    pub fn new(db: Db) -> Self {
        EmbeddingReduceWorker { db }
    }

    pub fn start(self) {
        let _ = tokio::spawn(async move {
            loop {
                let mut c = self.db.get().await;
                let v = Self::step(&mut c).context("error while running dimreduce worker");
                if let Err(e) = v {
                    log::error!("{:?}", e);
                }
                tokio::time::sleep(Duration::from_secs(5)).await;
            }
        });
    }

    pub fn step(c: &mut Connection) -> Result<()> {
        if !needs_reembed(&c)? {
            return Ok(());
        }

        log::info!("some musics need their embeddings reduced");
        let t = std::time::Instant::now();

        let transac = c.transaction()?;
        let mut all_embeddings = Tag::by_key(&transac, &TagKey::FullEmbedding)?;
        all_embeddings.retain(|v| v.vector.is_some());

        let mut vectors: Vec<Vector> = all_embeddings
            .iter_mut()
            .map(|v| v.vector.take().unwrap())
            .collect();

        let t_pca = std::time::Instant::now();
        pca(&mut vectors)?;
        log::info!("pca done in {:?}", t_pca.elapsed());

        for (mut tag, vector) in all_embeddings.into_iter().zip(vectors.into_iter()) {
            tag.vector = Some(vector);
            tag.key = TagKey::Embedding;
            Tag::insert_silent(&transac, tag)?;
        }
        transac.commit()?;

        log::info!("embedding reduced in {:?}", t.elapsed());

        Ok(())
    }
}

const N_COMPONENTS: usize = 64;

/// Projects the vectors on their first N_COMPONENTS principal axes (uncentered, i.e. U*S of the
/// SVD of the unit-normalized data matrix X), then re-normalizes them.
///
/// The axes are the top eigenvectors of the small d x d matrix X^T X, computed in f64 with an
/// iteration cap: X V = U S. A full iterative SVD of the n x d matrix never converged on a real
/// library (it spun a tokio worker at 100% CPU for hours). Axis signs may differ from the SVD,
/// which flips that coordinate for every vector alike and leaves all similarities unchanged.
pub fn pca(vectors: &mut Vec<Vector>) -> Result<()> {
    if vectors.len() < N_COMPONENTS {
        log::warn!("not enough vectors to reduce, skipping pca reduction");
        return Ok(());
    }
    let d = vectors[0].0.len();
    if vectors.iter().any(|v| v.0.len() != d) {
        bail!("embeddings have different dimensions");
    }

    // unit-normalize, in f64
    let rows: Vec<Vec<f64>> = vectors
        .iter()
        .map(|v| {
            let norm = v.0.iter().map(|&x| (x as f64) * (x as f64)).sum::<f64>().sqrt();
            v.0.iter()
                .map(|&x| if norm > 0.0 { x as f64 / norm } else { 0.0 })
                .collect()
        })
        .collect();

    // G = X^T X
    let mut g = nalgebra::DMatrix::<f64>::zeros(d, d);
    for r in &rows {
        for i in 0..d {
            let ri = r[i];
            if ri == 0.0 {
                continue;
            }
            for j in i..d {
                g[(i, j)] += ri * r[j];
            }
        }
    }
    for i in 0..d {
        for j in 0..i {
            g[(i, j)] = g[(j, i)];
        }
    }

    let eig = nalgebra::SymmetricEigen::try_new(g, 1e-12, 100_000)
        .context("eigen decomposition for pca did not converge")?;
    let mut order: Vec<usize> = (0..d).collect();
    order.sort_by(|&a, &b| eig.eigenvalues[b].total_cmp(&eig.eigenvalues[a]));
    let axes: Vec<usize> = order.into_iter().take(N_COMPONENTS.min(d)).collect();

    for (v, r) in vectors.iter_mut().zip(rows.iter()) {
        let projected: Vec<f64> = axes
            .iter()
            .map(|&k| (0..d).map(|i| r[i] * eig.eigenvectors[(i, k)]).sum())
            .collect();
        let norm = projected.iter().map(|x| x * x).sum::<f64>().sqrt();
        v.0 = projected
            .iter()
            .map(|&x| if norm > 0.0 { (x / norm) as f32 } else { 0.0 })
            .collect();
    }
    Ok(())
}

pub fn needs_reembed(c: &Connection) -> Result<bool> {
    let mut stmt = c.prepare_cached("SELECT music_id as id2 FROM tags WHERE key=?1 AND vector IS NOT NULL AND 0 = (SELECT COUNT(1) FROM tags WHERE key=?2 AND music_id=id2) LIMIT 1;")?;
    let v = stmt.query_row([TagKey::FullEmbedding, TagKey::Embedding], |_| Ok(true));

    if let Err(rusqlite::Error::QueryReturnedNoRows) = v {
        return Ok(false);
    }

    v.context("failed checking reembed")
}
