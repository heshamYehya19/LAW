import NarrativePlayer from './NarrativePlayer';
import { laborStory } from './laborStory';

export default function EmploymentStory({onClose}:{onClose:()=>void}) {
  return <NarrativePlayer story={laborStory} onClose={onClose}/>;
}
