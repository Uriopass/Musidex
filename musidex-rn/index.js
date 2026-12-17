/**
 * @format
 */

import 'react-native-gesture-handler';
import {AppRegistry} from 'react-native';
import App from './App';
import TrackPlayer from "react-native-track-player";

AppRegistry.registerComponent("Musidex", () => App);
TrackPlayer.registerPlaybackService(() => require('./service'));
