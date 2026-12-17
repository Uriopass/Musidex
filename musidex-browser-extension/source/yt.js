function parseURL(url) {
    if (!url) {
        return "";
    }
    if (!url.startsWith("http")) {
        url = "http://" + url;
    }
    while (url.endsWith("/")) {
        url = url.slice(0, url.length - 1);
    }
    return url;
}

let apiURL = "";
let metadata;
let selectedUser;
chrome.storage.local.get(['metadata', 'selecteduser', 'apiurl'], (res) => {
    apiURL = parseURL(res.apiurl);
    metadata = res.metadata;
    if (metadata) {
        if (selectedUser === undefined) {
            selectedUser = metadata.users[0];
        }
    }
    if (res.selecteduser) {
        selectedUser = res.selecteduser;
    }
});

function youtubeUpload(url) {
    if (apiURL === "" || selectedUser === undefined) {
        return;
    }
    let micon = document.getElementById("musidexMusicIcon");
    micon.setAttribute('fill', "#959595");
    return chrome.runtime.sendMessage({
        type: "youtubeUpload",
        apiURL: apiURL,
        url: url,
        uid: selectedUser.id,
    }).then((resp) => {
        if (!resp || !resp.ok) {
            console.log("musidex upload failed", resp);
            micon.setAttribute('fill', "#ce3d3d");
            return;
        }
        micon.setAttribute('fill', "#71c771");
    }).catch((e) => {
        console.log(e);
        micon.setAttribute('fill', "#ce3d3d");
    });
}

function musidexOnClick() {
    youtubeUpload(window.location.href);
}

function musidexChangeUser() {
    let d = document.getElementById("musidexUserSelect");
    let id = parseInt(d.value);
    if (!id) {
        return;
    }
    for (let user of metadata.users) {
        if (user.id === id) {
            selectedUser = user;
            chrome.storage.local.set({
                selecteduser: user,
            });
            break;
        }
    }
}

let showDiv = () => {
    setTimeout(showDiv, 1000);
    if(metadata === undefined || selectedUser === undefined) {
        return;
    }
    if (document.getElementById("musidexDiv")) {
        return;
    }
    let elems = document.querySelectorAll("#top-level-buttons-computed");
    let elem;
    for (let ielem of elems) {
        if(ielem.childElementCount >= 4 && ielem.childElementCount <= 7) {
            elem = ielem;
            break;
        }
    }
    if (!elem) {
        return;
    }

    let outerDiv = document.createElement("div");
    outerDiv.style.display = "flex";
    outerDiv.style.alignItems = "center";
    outerDiv.style.cursor = "pointer";
    outerDiv.id = "musidexDiv";

    let musicIconDiv = document.createElement("div");
    musicIconDiv.innerHTML = "<svg id=\"musidexMusicIcon\" xmlns=\"http://www.w3.org/2000/svg\" height=\"24px\" viewBox=\"0 0 24 24\" width=\"24px\" fill=\"#ad70bd\"><path d=\"M0 0h24v24H0V0z\" fill=\"none\"/><path d=\"M12 5v8.55c-.94-.54-2.1-.75-3.33-.32-1.34.48-2.37 1.67-2.61 3.07-.46 2.74 1.86 5.08 4.59 4.65 1.96-.31 3.35-2.11 3.35-4.1V7h2c1.1 0 2-.9 2-2s-.9-2-2-2h-2c-1.1 0-2 .9-2 2z\"/></svg>";
    musicIconDiv.onclick = musidexOnClick;
    musicIconDiv.title = "Add music to Musidex library";

    outerDiv.appendChild(musicIconDiv);

    let select = document.createElement("select");
    select.title = "Change selected user";
    select.style.color = "#ad70bd";
    select.style.maxWidth = "80px";
    select.style.border = "none";
    select.style.backgroundColor = "transparent";
    select.style.cursor = "pointer";
    select.onchange = musidexChangeUser;
    select.id = "musidexUserSelect";

    for (let user of metadata.users) {
        let option = document.createElement('option');
        option.selected = user.id === selectedUser.id;
        option.value = user.id.toString(10);
        option.innerText = user.name;
        select.appendChild(option);
    }
    outerDiv.appendChild(select);

    elem.appendChild(outerDiv);
};


setTimeout(showDiv, 1000);


