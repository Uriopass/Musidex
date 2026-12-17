// Uploads run here rather than in the content script: a youtube.com page (https) can't
// fetch a self-hosted http server (mixed content), and CORS doesn't apply to an extension
// that was granted access to the server's origin.
chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
	if (message?.type !== 'youtubeUpload') {
		return false;
	}

	fetch(message.apiURL + '/api/youtube_upload', {
		method: 'post',
		headers: {'Content-Type': 'application/json'},
		body: JSON.stringify({url: message.url, uid: message.uid}),
	}).then(resp => {
		// 409: already in the library, that's a success for the user
		sendResponse({ok: resp.ok || resp.status === 409, status: resp.status});
	}).catch(error => {
		sendResponse({ok: false, error: String(error)});
	});

	return true; // keep the channel open for the async sendResponse
});
