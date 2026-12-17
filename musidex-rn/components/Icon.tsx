import React from "react";
import MaterialIcons, {MaterialIconsIconName} from "@react-native-vector-icons/material-icons";
import {StyleProp, TextStyle} from "react-native";

type IconProps = {
    name: MaterialIconsIconName,
    size?: number,
    color?: string | false,
    style?: StyleProp<TextStyle>,
};

// Keeps the defaults react-native-elements' Icon had (24px), vector-icons defaults to 12px.
export default function Icon(props: IconProps) {
    return <MaterialIcons name={props.name}
                          size={props.size ?? 24}
                          color={props.color || undefined}
                          style={props.style}/>;
}
