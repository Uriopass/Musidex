use crate::utils::safe_join;
use std::path::PathBuf;

#[test]
fn test_safe_join() {
    assert_eq!(safe_join("storage", "a.mp3"), Some(PathBuf::from("storage/a.mp3")));
    assert_eq!(safe_join("storage", "./a/b.jpg"), Some(PathBuf::from("storage/a/b.jpg")));
    assert_eq!(safe_join("storage", "../secret"), None);
    assert_eq!(safe_join("storage", "a/../../secret"), None);
    assert_eq!(safe_join("storage", "/etc/passwd"), None);
    assert_eq!(safe_join("storage", ""), None);
    assert_eq!(safe_join("storage", "."), None);
}
