use crate::domain::entity::TagKey::{LocalM4A, LocalMP3, LocalOGG, LocalWEBM};
use crate::domain::entity::{MusicID, Tag};
use crate::infrastructure::db::Client;
use crate::utils::{get_file_range, safe_join};
use anyhow::{Context, Result};
use hyper::http::HeaderValue;

pub struct MusicMetadata {
    pub buf: Vec<u8>,
    /// (first byte, last byte, total size) for Content-Range
    pub range_size: (u64, u64, u64),
    pub content_type: &'static str,
    pub partial: bool,
}

pub enum StreamResult {
    Ok(MusicMetadata),
    RangeNotSatisfiable(u64),
}

pub async fn stream_music(
    c: Client<'_>,
    id: MusicID,
    range: Option<&HeaderValue>,
) -> Result<StreamResult> {
    let mut source_path = None;
    {
        let tags = Tag::by_id(&c, id)?;

        for tag in tags {
            if (tag.key == LocalMP3
                || tag.key == LocalOGG
                || tag.key == LocalM4A
                || tag.key == LocalWEBM)
                && tag.text.is_some()
            {
                source_path = tag.text;
                break;
            }
        }
    }
    // don't hold the db connection while doing file IO
    drop(c);
    let source_path = source_path.context("no streamable source found")?;

    let content_type = if source_path.ends_with("mp3") {
        "audio/mpeg"
    } else if source_path.ends_with("ogg") {
        "audio/ogg"
    } else if source_path.ends_with("m4a") {
        "audio/mp4"
    } else if source_path.ends_with("webm") {
        "audio/webm"
    } else {
        ""
    };

    // tag text is user-controllable (tag create endpoint), never let it escape storage
    let file_path = safe_join("./storage", &source_path).context("invalid source path")?;

    if let Some(rangev) = range {
        let len = tokio::fs::metadata(&file_path)
            .await
            .context("failed reading source metadata")?
            .len();
        let ranges = match http_range::HttpRange::parse_bytes(rangev.as_bytes(), len) {
            Ok(r) => r,
            Err(http_range::HttpRangeParseError::NoOverlap) => {
                return Ok(StreamResult::RangeNotSatisfiable(len))
            }
            Err(_) => bail!("could not decode range"),
        };
        let r = match ranges.get(0) {
            Some(r) if r.length > 0 => r,
            _ => return Ok(StreamResult::RangeNotSatisfiable(len)),
        };
        log::info!("asked with range {:?}: {:?}", r, rangev);
        let (buf, len) = get_file_range(&file_path, (r.start, r.start + r.length)).await?;
        let range_size = (
            r.start,
            (r.start + r.length)
                .saturating_sub(1)
                .min(len.saturating_sub(1)),
            len,
        );
        return Ok(StreamResult::Ok(MusicMetadata {
            buf,
            range_size,
            content_type,
            partial: true,
        }));
    }

    let buf = tokio::fs::read(&file_path)
        .await
        .context("failed reading source")?;

    let l = buf.len() as u64;
    let range_size = (0, l.saturating_sub(1), l);
    Ok(StreamResult::Ok(MusicMetadata {
        buf,
        range_size,
        content_type,
        partial: false,
    }))
}
