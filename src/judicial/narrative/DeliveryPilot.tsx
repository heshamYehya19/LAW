import NarrativePlayer from './NarrativePlayer';
import { pilotStory } from './pilotStory';
export default function PilotStory({onClose}:{onClose:()=>void}) {
 return <NarrativePlayer story={pilotStory} onClose={onClose}/>;
}
